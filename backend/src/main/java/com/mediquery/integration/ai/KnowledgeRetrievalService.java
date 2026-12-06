package com.mediquery.integration.ai;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import com.mediquery.module.illness.entity.Illness;
import com.mediquery.module.illness.mapper.IllnessMedicineRelMapper;
import com.mediquery.module.knowledge.dto.NormalizedSymptom;
import com.mediquery.module.knowledge.entity.DiseaseDepartment;
import com.mediquery.module.knowledge.dto.DiseaseMedicine;
import com.mediquery.module.knowledge.mapper.DiseaseDepartmentMapper;
import com.mediquery.module.knowledge.service.FollowUpQuestionService;
import com.mediquery.module.knowledge.service.GraphRetrievalService;
import com.mediquery.module.medicine.entity.Medicine;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * RAG 知识检索服务：根据用户问题从疾病/药品库中检索相关条目，
 * 格式化为 LLM 可直接理解的上下文字符串。
 *
 * <p>检索策略：
 * <ol>
 *   <li>中文按 2-4 字滑动窗口粗分词，并过滤停用词与纯数字词；</li>
 *   <li>交给 {@link RetrievalStrategy} 用一条 SQL 批量召回（疾病 1 条 + 药品 1 条），
 *       生产环境走 MySQL 全文索引，测试环境走 OR LIKE；</li>
 *   <li>在内存中按「名称命中 ×3、正文命中 ×1、词长加权」精排，取 Top3；</li>
 *   <li>格式化为 Markdown 注入 LLM 上下文。</li>
 * </ol>
 *
 * <p>演变过程（三步，每一步都是因为上一步被实测证明不够）：
 * <ol>
 *   <li>最初「每个关键词各调一次分页搜索」：一句 20+ 词的问题产生上百次数据库往返，
 *       且最终按插入顺序截断、与相关度无关；</li>
 *   <li>改成「全部关键词拼一条 OR LIKE」：往返降到 2 次，但 72 个 LIKE 条件
 *       让 MySQL 完全用不上索引，只能全表扫描；</li>
 *   <li>改成「MATCH ... AGAINST 走全文索引」：可用索引，且数据库侧就能按相关度返回。</li>
 * </ol>
 */
@Service
public class KnowledgeRetrievalService {

    /** 每类知识最多注入的条目数 */
    private static final int TOP_K = 3;
    /** 单次批量召回的上限，留足重排空间 */
    private static final int RECALL_LIMIT = 50;

    /**
     * 兜底检索的最低命中密度：命中得分 ÷ 切出的词数。
     *
     * <p>没有这个门槛时，只要分数 > 0 就能进 Top3 —— 而 2 字词命中正文一次就值 1 分，
     * 于是几个毫不相干的病能被凑成「参考来源」。真实事故：一句和疾病完全无关的咨询
     * 被标注成「参考了：口腔溃疡、胃溃疡、扁桃体炎」，用户以为系统在乱猜。
     *
     * <p>为什么用密度而不是固定分数：同样 3 分，38 个词的短主诉是「命中密集」，
     * 275 个词的长文则是「满篇噪声里凑出来的 3 分」—— 固定阈值区分不了这两者，
     * 而密度自动按输入长度归一。
     *
     * <p>0.10 是实测值（设计文档第 23 章）：正常主诉的命中密度普遍在 0.10 以上，
     * 纯噪声文本压到 0.01~0.04。
     */
    private static final double MIN_HIT_DENSITY = 0.10;

    /**
     * 名称命中豁免时，命中的词最少要几个字才算「说清楚了」。
     *
     * <p>见 {@link #keep} 的说明：两个字可能是完整病名（「乙肝」），
     * 也可能只是某个病名里的部位（「阴茎」之于「阴茎癌」）。
     * 完整病名由整名判定兜住，剩下的小于三个字的片段不再豁免。
     */
    private static final int CONCRETE_NAME_LENGTH = 3;

    /** 导入层数据源标记，与 `illness.data_source` 的取值一致（见 V5 迁移） */
    private static final String DATASET_SOURCE = "imported";

    private final RetrievalStrategy retrievalStrategy;
    private final IllnessMedicineRelMapper relMapper;
    private final GraphRetrievalService graphRetrievalService;
    private final DiseaseDepartmentMapper departmentMapper;

    private static final Logger log = LoggerFactory.getLogger(KnowledgeRetrievalService.class);

    public KnowledgeRetrievalService(RetrievalStrategy retrievalStrategy,
                                     IllnessMedicineRelMapper relMapper,
                                     GraphRetrievalService graphRetrievalService,
                                     DiseaseDepartmentMapper departmentMapper) {
        this.retrievalStrategy = retrievalStrategy;
        this.relMapper = relMapper;
        this.graphRetrievalService = graphRetrievalService;
        this.departmentMapper = departmentMapper;
    }

    /**
     * 检索产物：不只是喂给模型的文本，还有「到底参考了哪几条」。
     * <p>以前只返回 String，命中的条目名在拼进上下文的那一刻就丢了 ——
     * 想在前端标一句「参考了：病毒性感冒」都做不到，用户只能看到一段没有出处的黑盒回答。
     */
    public record Retrieved(String context, List<String> sources, List<String> departments) {

        /** 老调用方（只关心文本和来源）的快捷构造 */
        public Retrieved(String context, List<String> sources) {
            this(context, sources, List.of());
        }
    }

    /**
     * 根据用户输入检索相关知识，格式化为上下文文本。
     * 返回空字符串表示未找到匹配。
     */
    public String retrieve(String userMessage) {
        return retrieveWithSources(userMessage).context();
    }

    /** 同 {@link #retrieve(String)}，但额外带出命中的条目名（疾病名 + 药品名），供前端做来源标注。 */
    public Retrieved retrieveWithSources(String userMessage) {
        if (!StringUtils.hasText(userMessage)) return new Retrieved("", List.of());

        // 先走图谱：症状归一 → 疾病 → 科室/带条件的用药。
        // 这条路能回答「睡不着」这类老链路注定零命中的说法（详见 GraphRetrievalService 的类注释）。
        var graph = retrieveFromGraph(userMessage);
        if (!graph.isEmpty()) return formatGraph(graph);

        // 图谱只认出了「否定」的症状，一条都没承认 —— 这时绝不能退回关键词检索。
        // 关键词路径不看否定：「没有肿，也没受过伤」切出来的滑窗词里有「肿」「受过伤」，
        // 会去正文里找一模一样或相似的字，把患者刚刚排除的症状重新变成候选。
        // 实测（2026-12-06）那句追问在 1 万条病的库上召回到「新生儿缺氧缺血性脑病」。
        // 既然患者这一轮什么都没承认，正确的回答是「本轮无可参考的知识」，而不是硬凑。
        if (!graph.denied().isEmpty()) return new Retrieved("", List.of());

        // 图谱没命中，说明用户说的症状还没进词表。这时退回关键词检索 ——
        // 宁可给一条粗一点的上下文，也不要因为知识库没录全就什么都不给。
        var keywords = tokenize(userMessage);
        if (keywords.isEmpty()) return new Retrieved("", List.of());

        var illnesses = rankIllnesses(keywords);
        var medicines = rankMedicines(keywords);

        var context = new StringBuilder();
        if (!illnesses.isEmpty()) {
            context.append("【参考知识库 · 疾病】\n");
            for (var i : illnesses) context.append(formatIllness(i));
        }
        if (!medicines.isEmpty()) {
            context.append("【参考知识库 · 药品】\n");
            for (var m : medicines) context.append(formatMedicine(m));
        }

        // 名称去重（同名疾病/药品理论上只有一条，但 LinkedHashSet 防御性地保序去重）
        var sources = new LinkedHashSet<String>();
        for (var i : illnesses) sources.add(i.getName());
        for (var m : medicines) sources.add(m.getName());
        return new Retrieved(context.toString(), List.copyOf(sources), departmentsOf(illnesses));
    }

    /**
     * 从兜底路径命中的疾病里取科室，规则与图谱路径一致：只取每个病的首选科室，去重保序。
     *
     * <p>为什么兜底路径也要给科室：实测「痔疮出血了」这句，症状词表里没有「出血」这个症状
     * （便血的别名只有「大便带血/血便/拉血/擦纸有血」），于是图谱零命中、退回关键词检索，
     * 命中了「痔疮」这个病 —— 但 {@code Retrieved} 的老构造只带 sources，
     * 前端于是显示「参考了：痔疮」却推荐不出科室，用户点开只看到「可以先挂：」后面一片空白。
     *
     * <p>查不到不是错误：疾病可能本来就没有科室边（导入层有少量），
     * 这时返回空列表，前端不渲染那一行即可。
     */
    private List<String> departmentsOf(List<Illness> illnesses) {
        if (illnesses == null || illnesses.isEmpty()) return List.of();
        var ids = illnesses.stream()
                .map(Illness::getId)
                .filter(java.util.Objects::nonNull)
                .distinct()
                .toList();
        if (ids.isEmpty()) return List.of();
        try {
            var edges = departmentMapper.selectByIllnessIds(ids);
            if (edges == null || edges.isEmpty()) return List.of();
            // selectByIllnessIds 已按 (illness_id, priority) 排序，直接取每个病的首条
            var hints = new LinkedHashSet<String>();
            for (var edge : edges) {
                if (edge.getPriority() != null && edge.getPriority() == 1
                        && StringUtils.hasText(edge.getDepartment())) {
                    hints.add(edge.getDepartment());
                }
            }
            return List.copyOf(hints);
        } catch (RuntimeException e) {
            // 科室只是锦上添花，查失败不该让整轮问诊降级
            log.warn("兜底路径补科室失败 illnessIds={}，跳过", ids, e);
            return List.of();
        }
    }

    /**
     * 走图谱检索，失败了就当没命中。
     *
     * <p>这一个 try 是整条链路的保险丝：知识库表缺失、SQL 语法错、数据库连不上 ——
     * 任何一种都只会让这一轮少一点上下文，绝不会让用户收不到回复。
     * 老的关键词检索还在后面兜底，所以最坏情况就是回到改造前的水平。
     */
    private GraphRetrievalService.Result retrieveFromGraph(String userMessage) {
        try {
            return graphRetrievalService.retrieve(userMessage);
        } catch (Exception e) {
            log.warn("图谱检索异常，退回关键词检索", e);
            return GraphRetrievalService.Result.empty();
        }
    }

    /**
     * 把图谱结果排成给模型看的上下文。
     *
     * <p>与 {@link #formatIllness} 的差别，逐条都是为了「少说错话」：
     * <ul>
     *   <li><b>先说识别到了什么症状</b>，并回显用户原话。模型会照着这个措辞复述
     *       （「你说的睡不着，对应失眠」），用户立刻知道系统听懂了没有；</li>
     *   <li><b>科室带优先级</b>：门诊建议只给第一个，其余写「也可考虑」。
     *       平铺五个科室让用户自己挑，等于没建议；</li>
     *   <li><b>用药必须带条件</b>：没有 indication 的药直接不输出。这条最关键 ——
     *       阿莫西林三个字裸奔出去，就是在暗示「感冒吃这个」；</li>
     *   <li><b>红旗单独列</b>：不进主结论，单独一段「这些情况要立刻就医」，
     *       免得模型把它当成鉴别诊断的一部分。</li>
     * </ul>
     */
    private Retrieved formatGraph(GraphRetrievalService.Result result) {
        var sb = new StringBuilder();

        var symptoms = result.symptoms();
        if (!symptoms.isEmpty()) {
            sb.append("【本轮识别到的症状】\n");
            for (var s : symptoms) {
                sb.append("- ").append(s.getSymptomName());
                // 只有在用户说的不是标准名时才回显，否则会写出「失眠（你说的是失眠）」
                if (s.getMatchedText() != null && !s.getMatchedText().equals(s.getSymptomName())) {
                    sb.append("（你说的是「").append(s.getMatchedText()).append("」）");
                }
                if (StringUtils.hasText(s.getBodyPart())) {
                    sb.append(" · 部位：").append(s.getBodyPart());
                }
                sb.append("\n");
            }
            sb.append("\n");
        }

        appendDenied(sb, result.denied());

        sb.append("【参考知识库 · 可能相关的疾病】\n");
        var sources = new LinkedHashSet<String>();
        var departmentHints = new LinkedHashSet<String>();
        for (var entry : result.entries()) {
            var primary = entry.primaryDepartment();
            if (StringUtils.hasText(primary)) departmentHints.add(primary);
            var d = entry.disease();
            sb.append("## 疾病：").append(d.getIllnessName()).append("\n");
            sources.add(d.getIllnessName());
            if (StringUtils.hasText(d.getCause()))
                sb.append("- 病因：").append(d.getCause()).append("\n");
            if (StringUtils.hasText(d.getSymptom()))
                sb.append("- 典型表现：").append(d.getSymptom()).append("\n");
            if (StringUtils.hasText(d.getSpecialSymptom()))
                sb.append("- 特殊说明：").append(d.getSpecialSymptom()).append("\n");
            appendDepartments(sb, entry.departments());
            appendMedicines(sb, entry.medicines());
            sb.append("\n");
        }

        var redFlags = collectRedFlagDiseases(result);
        if (!redFlags.isEmpty()) {
            sb.append("【需要立即就医的提示】\n");
            sb.append("- 以下疾病在你的描述里出现了「红旗症状」：")
              .append(String.join("、", redFlags)).append("\n");
            sb.append("- 红旗症状的意思是「这个表现本身就该马上看医生」，"
                      + "不代表一定得了这些病。请优先排除紧急情况。\n\n");
        }

        appendQuestions(sb, result.questions());

        return new Retrieved(sb.toString(), List.copyOf(sources), List.copyOf(departmentHints));
    }

    /**
     * 患者明确否认的症状。
     *
     * <p>这一段存在的理由不是「记录得更全」，是<b>防止颠倒过来的事实</b>。
     * 疾病条目里写着「发热为主」，患者上一句刚说「没有发烧」——
     * 如果上下文里不写这一句，模型极大概率照着条目反问「有发热吗」，
     * 或者更糟，直接说「你发热说明……」。患者已经主动排除的方向，
     * 系统又捡回来，比压根不问更伤信任。
     *
     * <p>措辞上刻意写「按没有来理解，不要再问」，而不是「否认了发热」：
     * 后者是给工程师看的术语，模型读了未必知道该怎么做。
     */
    private void appendDenied(StringBuilder sb, List<NormalizedSymptom> denied) {
        if (denied == null || denied.isEmpty()) {
            return;
        }
        sb.append("【患者明确否认的症状】\n");
        for (var s : denied) {
            sb.append("- ").append(s.getSymptomName());
            if (s.getMatchedText() != null && !s.getMatchedText().equals(s.getSymptomName())) {
                sb.append("（他说的原话是「").append(s.getMatchedText()).append("」）");
            }
            sb.append("\n");
        }
        sb.append("- 这些按「没有」来理解，不要再问一遍，也不要拿它们当理由推断病情；\n");
        sb.append("- 但否认可信度低于肯定：如果别的表现强烈指向某个病，可以换个角度确认一次。\n\n");
    }

    /**
     * 追问建议：区分度最高的一两个问题。
     *
     * <p>这一段是给模型「参考着问」的，不是让它照抄。所以每条都写清楚
     * 答「有」和答「没有」分别意味着什么 —— 模型只有知道答案会带来什么，
     * 才问得像医生，而不是像表单。
     *
     * <p>措辞上刻意加了「如果用户已经说过就不用再问」：多轮对话里
     * 患者常常一口气说完三件事，系统还照着模板问「有没有发热」是很蠢的。
     */
    private void appendQuestions(StringBuilder sb, List<FollowUpQuestionService.Question> questions) {
        if (questions == null || questions.isEmpty()) {
            return;
        }
        sb.append("【可以追问的问题】\n");
        sb.append("- 这几个问题最能区分上面的候选病。挑一两个问，不要一次全问完；\n");
        sb.append("- 用户已经描述过的不必再问；紧急情况优先提醒就医，别追问细节。\n");
        for (var q : questions) {
            sb.append("- 有没有「").append(q.symptomName()).append("」？")
              .append(q.hint()).append("\n");
        }
        sb.append("\n");
    }

    private void appendDepartments(StringBuilder sb, List<DiseaseDepartment> departments) {
        if (departments == null || departments.isEmpty()) return;
        var first = departments.get(0);
        sb.append("- 建议科室：").append(first.getDepartment());
        if (StringUtils.hasText(first.getReason())) {
            sb.append("（").append(first.getReason()).append("）");
        }
        sb.append("\n");
        if (departments.size() > 1) {
            var others = departments.stream().skip(1)
                    .map(DiseaseDepartment::getDepartment)
                    .collect(Collectors.joining("、"));
            sb.append("- 也可考虑：").append(others).append("\n");
        }
    }

    /**
     * 用药边：没有适应症说明的药一律不输出。
     *
     * <p>这不是保守，是纠错。改造前 {@code illness_medicine_rel} 只有两个外键，
     * 于是「阿莫西林 → 病毒性感冒」这条边在库里长得和一条正确边一模一样，
     * 模型照着念就是在给病毒感染推抗生素。加一列 {@code indication} 之后，
     * 写不出「什么情况下才用」的边自然就消失了 —— 补不出来，就说明它本来就不该存在。
     */
    private void appendMedicines(StringBuilder sb, List<DiseaseMedicine> medicines) {
        if (medicines == null || medicines.isEmpty()) return;
        var usable = medicines.stream()
                .filter(m -> StringUtils.hasText(m.getIndication()))
                .toList();
        if (usable.isEmpty()) {
            sb.append("- 用药提示：知识库里没有针对本病的明确用药建议，不要自行服药\n");
            return;
        }
        for (var m : usable) {
            sb.append("- 用药提示：").append(m.getMedicineName())
              .append(" —— ").append(m.getIndication());
            var line = lineLabel(m.getLineOfTreatment());
            if (line != null) sb.append("；").append(line);
            sb.append("\n");
        }
    }

    /** 治疗线转成人话。0 / null 表示未分级，不输出，免得模型把「未分级」念成「随便用」。 */
    private static String lineLabel(Integer lineOfTreatment) {
        if (lineOfTreatment == null) return null;
        return switch (lineOfTreatment) {
            case 1 -> "一线用药";
            case 2 -> "二线用药";
            case 3 -> "需医生评估后考虑";
            default -> null;
        };
    }

    private static List<String> collectRedFlagDiseases(GraphRetrievalService.Result result) {
        var out = new ArrayList<String>();
        for (var entry : result.entries()) {
            if (Boolean.TRUE.equals(entry.disease().getHasRedFlag())) {
                out.add(entry.disease().getIllnessName());
            }
        }
        return out;
    }

    /** 批量召回后按相关度取 Top3 */
    private List<Illness> rankIllnesses(List<String> keywords) {
        var candidates = retrievalStrategy.recallIllnesses(keywords, RECALL_LIMIT);
        var ranked = candidates.stream()
                .map(i -> Map.entry(i, scoreIllness(i, keywords)))
                .filter(e -> keep(e.getKey(), e.getValue(), keywords.size()))
                .sorted(Comparator.comparingInt(
                        (Map.Entry<Illness, ScoreDetail> e) -> e.getValue().total()).reversed())
                .limit(TOP_K)
                .map(Map.Entry::getKey)
                .collect(Collectors.toList());

        // 只给最终入选的 Top3 补关联药品，不是给整个 50 条召回窗口补：
        // 排名之外的条目根本不会进上下文，逐条查关联表纯属浪费 SQL。
        for (var illness : ranked) attachMedicines(illness);
        return ranked;
    }

    /**
     * 兜底路径的入选判据。
     *
     * <p>两条放行理由，满足任一即可：
     * <ol>
     *   <li><b>名称命中够具体</b> —— 患者亲口说出完整病名（「乙肝」「便秘」），或者命中的词
     *       至少三个字（「偏头痛」「口腔溃疡」）。这本身就是强信号，不该因为正文没再命中
     *       而被门槛拦掉；</li>
     *   <li><b>正文命中够密集</b> —— 命中得分占切出词数的比例达到 {@link #MIN_HIT_DENSITY}。</li>
     * </ol>
     *
     * <p>反过来，长文本里靠零星通用词凑出来的低密度命中会被挡在门外。
     *
     * <p><b>为什么名称命中也要分「够不够具体」：</b>医学病名里大量是「部位 + 病」的构词法，
     * 「阴茎癌」「胃癌」「腰痛」的前两个字本身就是常用词。只看「名称命中了没有」，
     * 一段与疾病无关的说明文字里出现一次「阴茎」就会把「阴茎癌」捞进参考来源——
     * 这正是用户投诉的那个现象。但也不能一律要求三个字：「乙肝」两个字就是完整病名，
     * 患者说「查出乙肝好多年了」必须能召回。所以判据是「整名说出」或「词长 ≥ 3」，
     * 两者满足其一即可，其余仍交给密度门槛。
     */
    private static boolean keep(ScoreDetail detail, int keywordCount) {
        if (detail.total() <= 0) return false;
        if (detail.exactNameHit() || detail.longestNameHit() >= CONCRETE_NAME_LENGTH) return true;
        return detail.total() / (double) Math.max(keywordCount, 1) >= MIN_HIT_DENSITY;
    }

    /**
     * 疾病路径的入选判据：在 {@link #keep} 之上再加一条「导入层只认病名」。
     *
     * <p>人工精修的 91 条疾病，正文是我们自己写的短句（几十字），命中一个症状词
     * 就是真的在说这个病。而导入的 8000 多条来自公开语料，{@code cause} 字段
     * 是一两千字的百科文章 —— 里面「就是」「反复」「开始」这种两字碎片必然存在，
     * 用滑窗切出来的词去撞它，撞上的东西没有任何医学含义。
     *
     * <p>实测（2026-12-06）：第二轮追问「没有肿，也没受过伤，就是反复抱小孩之后开始的」
     * 召回了「新生儿缺氧缺血性脑病 / 早期乳腺癌 / 非典」，命中的词是
     * 「后开始的」「就是」「反复」「开始」。这不是阈值问题 —— 长文里密度算不高，
     * 但候选池里总有那么几条刚好排进前三。
     *
     * <p>导入层只保留<strong>病名命中</strong>这一条路：患者要么直接说出了病名
     * （「乙肝」「痛风」），要么这个词够长够具体（三个字以上）。正文匹配只对人工层开放。
     * 放弃的是「用口语症状去命中导入病」这件事 —— 那条路本来就该走图谱
     * （{@link GraphRetrievalService} 的症状边），不该由一篇百科文章的文本来兜。
     */
    private static boolean keep(Illness illness, ScoreDetail detail, int keywordCount) {
        if (DATASET_SOURCE.equalsIgnoreCase(illness.getDataSource())
                && !detail.exactNameHit() && detail.longestNameHit() < CONCRETE_NAME_LENGTH) {
            return false;
        }
        return keep(detail, keywordCount);
    }

    /**
     * 补关联药品。
     *
     * <p>{@code Illness.medicines} 是 {@code @TableField(exist = false)} 的关联字段，
     * 召回拿到的实体里它永远是 null。以前只有
     * {@link com.mediquery.module.illness.service.IllnessService#getById} 会去查关联表，
     * 而它挂在「疾病详情页」上 —— 详情页随重构删掉了，于是 {@link #formatIllness}
     * 里那句「关联药品」在生产路径上从来没输出过，模型拿到的永远是半条知识。
     *
     * <p>语义是「这一篇疾病通常用什么药」，给模型做判断参考，不构成用药推荐。
     */
    private void attachMedicines(Illness illness) {
        if (illness == null || illness.getId() == null || illness.getMedicines() != null) return;
        try {
            var medicines = relMapper.findMedicinesByIllnessId(illness.getId());
            illness.setMedicines(medicines == null ? List.of() : medicines);
        } catch (Exception e) {
            // 关联表查失败不该让整轮问诊挂掉：没有关联药品只是少一点上下文，
            // 而抛出去会让用户连回复都收不到。
            log.warn("补关联药品失败 illnessId={}，跳过", illness.getId(), e);
            illness.setMedicines(List.of());
        }
    }

    /** 批量召回后按相关度取 Top3 */
    private List<Medicine> rankMedicines(List<String> keywords) {
        var candidates = retrievalStrategy.recallMedicines(keywords, RECALL_LIMIT);
        return candidates.stream()
                .map(m -> Map.entry(m, scoreMedicine(m, keywords)))
                .filter(e -> keep(e.getValue(), keywords.size()))
                .sorted(Comparator.comparingInt(
                        (Map.Entry<Medicine, ScoreDetail> e) -> e.getValue().total()).reversed())
                .limit(TOP_K)
                .map(Map.Entry::getKey)
                .collect(Collectors.toList());
    }

    /**
     * 相关度打分：命中词越多分越高；命中词越长分越高（4 字词比 2 字词更具区分度）。
     * 名称命中权重最高，其次是功效/症状描述。
     */
    private ScoreDetail scoreIllness(Illness illness, List<String> keywords) {
        var name = nullToEmpty(illness.getName());
        var body = nullToEmpty(illness.getCause()) + nullToEmpty(illness.getSymptom())
                + nullToEmpty(illness.getSpecialSymptom());
        return scoreAgainst(name, body, keywords);
    }

    private ScoreDetail scoreMedicine(Medicine medicine, List<String> keywords) {
        var name = nullToEmpty(medicine.getName());
        var body = nullToEmpty(medicine.getKeyword()) + nullToEmpty(medicine.getEffect());
        return scoreAgainst(name, body, keywords);
    }

    /**
     * 打分并记录「名称有没有直接命中」。
     *
     * <p>名称命中要单独记下来：它是「患者说了病名」的强信号，
     * 光看总分区分不了「说了病名」和「正文里凑了几个通用词」——
     * 两种情况的分数可能一样高。
     */
    private ScoreDetail scoreAgainst(String name, String body, List<String> keywords) {
        int score = 0;
        boolean exact = false;
        int longest = 0;
        for (var kw : keywords) {
            // 词长加权：2 字 +1，3 字 +2，4 字及以上 +3
            int weight = Math.min(kw.length() - 1, 3);
            if (name.contains(kw)) {
                score += weight * 3;   // 名称命中权重最高
                if (kw.equals(name)) {
                    exact = true;
                }
                longest = Math.max(longest, kw.length());
            } else if (body.contains(kw)) {
                score += weight;       // 正文命中
            }
        }
        return new ScoreDetail(score, exact, longest);
    }

    private static String nullToEmpty(String s) {
        return s == null ? "" : s;
    }

    /** 打分结果：总分 + 名称命中情况（后者是兜底路径的放行依据之一） */
    private record ScoreDetail(int total, boolean exactNameHit, int longestNameHit) { }

    /**
     * 拆词：中文无空格，使用滑动窗口提取 2-4 字短词作为搜索关键词。
     * 同时过滤常见无意义词与纯数字词。
     *
     * <p><b>先抹掉停用词再滑窗，而不是滑窗之后再判。</b>
     * 这两件事不一样：「怎么办」整词在停用词表里，但滑窗会切出「怎么」「么办」，
     * 它们不在表里，于是照样被拿去查库。用户只打一句「怎么办」时，
     * 旧实现会发出一次注定零命中的检索，白跑一遍数据库与全文索引。
     * 这个问题是在写 {@code onlyStopWordsSkipsRecall} 时暴露的 ——
     * 那条测试最初是红的，改的是实现不是测试。
     */
    private static final Set<String> STOP_WORDS = Set.of(
            "什么", "怎么样", "如何", "为什么", "怎么办", "可以吗", "有没有",
            "哪些", "哪个", "请问", "帮我", "我想", "一下", "推荐", "应该",
            "需要", "是什么", "了吗", "呢", "吧", "呀", "啊", "吗"
    );

    /** 按长度降序，保证「怎么样」先于「么样」被抹掉 */
    private static final List<String> STOP_WORDS_BY_LENGTH =
            STOP_WORDS.stream()
                    .sorted(Comparator.comparingInt(String::length).reversed())
                    .toList();

    private List<String> tokenize(String msg) {
        // 去标点与空白
        var cleaned = msg.replaceAll("[？?！!。，,、；;：:（）()\\s]+", "");
        if (cleaned.isEmpty()) return List.of();
        // 先把停用词整段抹掉，剩下的才是有信息量的部分
        var stem = stripStopWords(cleaned);
        if (stem.isEmpty()) return List.of();
        var result = new LinkedHashSet<String>();
        // 滑动窗口：4字 → 3字 → 2字，长词优先（长词区分度更高）
        for (int len = 4; len >= 2; len--) {
            for (int i = 0; i + len <= stem.length(); i++) {
                var token = stem.substring(i, i + len);
                if (STOP_WORDS.contains(token)) continue;
                if (isAllDigits(token)) continue;
                result.add(token);
            }
        }
        return new ArrayList<>(result);
    }

    /** 按长度从长到短抹除停用词 */
    private static String stripStopWords(String s) {
        var out = s;
        for (var sw : STOP_WORDS_BY_LENGTH) {
            if (out.contains(sw)) out = out.replace(sw, "");
        }
        return out;
    }


    private static boolean isAllDigits(String s) {
        for (int i = 0; i < s.length(); i++) {
            if (!Character.isDigit(s.charAt(i))) return false;
        }
        return true;
    }

    private String formatIllness(Illness i) {
        var sb = new StringBuilder();
        sb.append("## 疾病：").append(i.getName()).append("\n");
        if (StringUtils.hasText(i.getCause()))
            sb.append("- 病因：").append(i.getCause()).append("\n");
        if (StringUtils.hasText(i.getSymptom()))
            sb.append("- 症状：").append(i.getSymptom()).append("\n");
        if (StringUtils.hasText(i.getSpecialSymptom()))
            sb.append("- 特殊说明：").append(i.getSpecialSymptom()).append("\n");
        // 科室名来自 illness_category 的回填（IllnessService#fillCategoryNames）。
        // 有了这一行，模型建议科室时是照着真实存在过的科室说，而不是自由发挥。
        if (StringUtils.hasText(i.getCategoryName()))
            sb.append("- 常见科室：").append(i.getCategoryName()).append("\n");
        var medicines = i.getMedicines();
        if (medicines != null && !medicines.isEmpty()) {
            var names = medicines.stream().map(Medicine::getName).collect(Collectors.joining("、"));
            sb.append("- 关联药品：").append(names).append("\n");
        }
        sb.append("\n");
        return sb.toString();
    }

    private String formatMedicine(Medicine m) {
        var sb = new StringBuilder();
        sb.append("## 药品：").append(m.getName()).append("\n");
        if (StringUtils.hasText(m.getEffect()))
            sb.append("- 功效：").append(m.getEffect()).append("\n");
        if (StringUtils.hasText(m.getUsageDosage()))
            sb.append("- 用法用量：").append(m.getUsageDosage()).append("\n");
        if (StringUtils.hasText(m.getContraindication()))
            sb.append("- 禁忌：").append(m.getContraindication()).append("\n");
        if (StringUtils.hasText(m.getInteraction()))
            sb.append("- 药物相互作用：").append(m.getInteraction()).append("\n");
        sb.append("\n");
        return sb.toString();
    }
}
