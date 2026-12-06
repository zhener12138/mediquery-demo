package com.mediquery.integration.ai;

import com.mediquery.module.illness.entity.Illness;
import com.mediquery.module.knowledge.service.GraphRetrievalService;
import com.mediquery.module.knowledge.dto.NormalizedSymptom;
import com.mediquery.module.illness.service.IllnessService;
import com.mediquery.module.medicine.entity.Medicine;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

/**
 * {@link KnowledgeRetrievalService} 的重排与截断逻辑。
 *
 * <p>为什么这个测试值得写：全文检索改造之后，「召回」交给了数据库，
 * 「排序」仍留在内存里（名称命中 ×3、正文 ×1、词长加权）。
 * 如果只测召回不测排序，那么把 {@code scoreAgainst} 的权重改坏、
 * 或者把 {@code TOP_K} 截断去掉，测试都不会红 —— 而用户会直接看到
 * 一连串不相关的疾病排在第一位。
 *
 * <p>用 {@link LikeRetrieval} 接真 Service 太重，这里直接用 mock 的
 * {@link RetrievalStrategy}，把「候选集」当成输入注入，只验证内存这一段的语义。
 */
class KnowledgeRetrievalServiceTest {

    private RetrievalStrategy strategy;
    private com.mediquery.module.illness.mapper.IllnessMedicineRelMapper relMapper;
    private GraphRetrievalService graphRetrievalService;
    private com.mediquery.module.knowledge.mapper.DiseaseDepartmentMapper departmentMapper;
    private KnowledgeRetrievalService service;

    @BeforeEach
    void setUp() {
        strategy = mock(RetrievalStrategy.class);
        relMapper = mock(com.mediquery.module.illness.mapper.IllnessMedicineRelMapper.class);
        // 默认查不到关联药品：绝大多数用例关心的不是这条链路，
        // 显式给个空列表，免得 Mockito 对未打桩的 List 返回 null 干扰断言。
        when(relMapper.findMedicinesByIllnessId(anyInt())).thenReturn(List.of());
        // 图谱检索默认空命中：这一半的用例验证的是「关键词检索」那条老路径，
        // 图谱命中会短路它，所以必须显式关掉。图谱自己的语义另有专门用例。
        graphRetrievalService = mock(GraphRetrievalService.class);
        when(graphRetrievalService.retrieve(anyString()))
                .thenReturn(GraphRetrievalService.Result.empty());
        // 科室同理：默认查不到，需要验证的用例自己打桩
        departmentMapper = mock(com.mediquery.module.knowledge.mapper.DiseaseDepartmentMapper.class);
        when(departmentMapper.selectByIllnessIds(anyList())).thenReturn(List.of());
        service = new KnowledgeRetrievalService(strategy, relMapper, graphRetrievalService,
                departmentMapper);
    }

    private static Illness illness(int id, String name, String cause, String symptom) {
        var i = new Illness();
        i.setId(id);
        i.setName(name);
        i.setCause(cause);
        i.setSymptom(symptom);
        i.setStatus(1);
        return i;
    }

    private static Medicine medicine(int id, String name, String keyword, String effect) {
        var m = new Medicine();
        m.setId(id);
        m.setName(name);
        m.setKeyword(keyword);
        m.setEffect(effect);
        m.setStatus(1);
        return m;
    }

    private static com.mediquery.module.knowledge.entity.DiseaseDepartment department(
            int illnessId, String name, int priority) {
        var d = new com.mediquery.module.knowledge.entity.DiseaseDepartment();
        d.setIllnessId(illnessId);
        d.setDepartment(name);
        d.setPriority(priority);
        return d;
    }

    @Test
    @DisplayName("兜底路径也要带出科室：只给 sources 不给科室，前端「可以先挂」后面是空的")
    void fallbackPathAlsoCarriesDepartments() {
        // 复现「痔疮出血了」：症状词表里没有「出血」，图谱零命中，
        // 于是退回关键词检索，靠病名「痔疮」命中。
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(40, "痔疮", "肛垫下移", "便血、肛门肿物脱出")));
        when(departmentMapper.selectByIllnessIds(anyList())).thenReturn(List.of(
                department(40, "外科", 1),
                department(40, "肛肠科", 2)));

        var retrieved = service.retrieveWithSources("痔疮出血了");

        assertThat(retrieved.sources()).containsExactly("痔疮");
        assertThat(retrieved.departments())
                .as("只取首选科室；备选科室留给「也可考虑」那一行，不该顶到首行")
                .containsExactly("外科");
    }

    @Test
    @DisplayName("兜底路径查不到科室时返回空列表，不抛也不返回 null")
    void fallbackPathWithoutDepartmentsIsEmpty() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(40, "痔疮", "肛垫下移", "便血、肛门肿物脱出")));
        // setUp 里已默认 selectByIllnessIds 返回空

        var retrieved = service.retrieveWithSources("痔疮出血了");

        assertThat(retrieved.sources()).containsExactly("痔疮");
        assertThat(retrieved.departments()).isEmpty();
    }

    @Test
    @DisplayName("兜底路径的科室查询失败只是少一行提示，不能让整轮问诊挂掉")
    void departmentLookupFailureIsSwallowed() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(40, "痔疮", "肛垫下移", "便血、肛门肿物脱出")));
        when(departmentMapper.selectByIllnessIds(anyList()))
                .thenThrow(new RuntimeException("数据库抖了一下"));

        var retrieved = service.retrieveWithSources("痔疮出血了");

        assertThat(retrieved.sources()).containsExactly("痔疮");
        assertThat(retrieved.departments()).isEmpty();
    }

    @Test
    @DisplayName("sources 带出命中条目名：疾病名与药品名，供前端做来源标注")
    void sourcesCarryHitNames() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "咳嗽变异性哮喘", "气道高反应", "干咳")));
        // 药品必须真的命中「咳嗽」才会被收进 Top-K —— 相关度为 0 的条目本来就该被过滤
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of(
                medicine(9, "川贝止咳糖浆", "止咳化痰", "用于咳嗽、咳痰")));

        var retrieved = service.retrieveWithSources("咳嗽怎么办");

        // 上下文不变（老调用方行为不变），新增的 sources 是纯增量
        assertThat(retrieved.context()).contains("咳嗽变异性哮喘").contains("川贝止咳糖浆");
        assertThat(retrieved.sources()).containsExactly("咳嗽变异性哮喘", "川贝止咳糖浆");
    }

    @Test
    @DisplayName("相关度为 0 的药品不进 sources：来源标注不能挂无关条目")
    void irrelevantMedicineNeverEntersSources() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "咳嗽变异性哮喘", "气道高反应", "干咳")));
        // 「布洛芬」与「咳嗽」零相关（名称、keyword、effect 都不含），必须被 score>0 过滤
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of(
                medicine(9, "布洛芬", "退热镇痛", "缓解轻中度疼痛")));

        var retrieved = service.retrieveWithSources("咳嗽怎么办");

        assertThat(retrieved.context()).contains("咳嗽变异性哮喘").doesNotContain("布洛芬");
        assertThat(retrieved.sources()).containsExactly("咳嗽变异性哮喘");
    }

    @Test
    @DisplayName("长文本里零星的通用词不该凑成来源标注")
    void genericWordsInLongTextDoNotProduceSources() {
        // 真实事故（2026-12-03）：用户问了一段与疾病完全无关的咨询，
        // 界面却标注「参考了：口腔溃疡、胃溃疡、扁桃体炎」。
        // 根因：兜底路径只要求 score > 0，而这三个病各自靠正文里的
        // 「压力」「出现」「明显」各得 1 分。
        // 这里用同样的字段布局复现：三个病各含一个通用词，谁都不该进 sources。
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "口腔溃疡", "压力大容易起", "出现明显疼痛"),
                illness(2, "胃溃疡", "压力大、饮食不规律", "上腹部规律性疼痛"),
                illness(3, "扁桃体炎", "细菌或病毒感染", "咽痛明显")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        // 一段约 90 字、与疾病无关的文本：能切出大量词，
        // 命中却只有「压力」「出现」「明显」这几个通用词
        var text = "只让女友用手轻抚，你专注感受热触压力，一旦出现明显发紧或上冲感，"
                + "就轻声说停，等十秒再继续，目标不是忍，是学会识别那个临界前一秒的身体信号，"
                + "那这个和我自己训练有什么不同吗";

        var retrieved = service.retrieveWithSources(text);

        assertThat(retrieved.sources()).as("无关文本不该把通用词命中的病标成参考来源").isEmpty();
        assertThat(retrieved.context()).isEmpty();
    }

    @Test
    @DisplayName("名称命中永远不会被密度门槛拦掉：患者说了病名就得认")
    void nameHitBypassesDensityGate() {
        // 长文本里只出现一次病名，密度极低，但「说了这个病名」是强信号
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "便秘", "肠道蠕动慢", "排便次数减少")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        var text = "医生你好我想问一下便秘这个问题该怎么调理，"
                + "平时我作息还算规律也喝水，但就是不太顺畅，"
                + "想听听你的建议看看需不需要去医院检查一下";

        assertThat(service.retrieveWithSources(text).sources()).containsExactly("便秘");
    }

    @Test
    @DisplayName("两个字只是病名的片段时不再豁免：长文本「阴茎」不召回「阴茎癌」")
    void shortNameFragmentDoesNotBypassGate() {
        // 真实事故（2026-12-06）：用户问性行为方面的知识，界面标注「参考了：阴茎癌」。
        // 「阴茎」两个字是「阴茎癌」的前缀，但整篇文本里没提过「阴茎癌」，
        // 它只是病名里的部位，跟「压力」之于「口腔溃疡」是同一类噪声。
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "阴茎癌", "包皮过长、HPV 感染", "阴茎肿块、溃疡、出血"),
                illness(2, "口腔溃疡", "压力大容易起", "出现明显疼痛")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        var text = "只让女友用手轻抚阴茎（不揉、不快速摩擦），那这个和我自己手淫训练"
                + "有什么不同吗，我需要的是脱敏训练";

        assertThat(service.retrieveWithSources(text).sources()).isEmpty();
    }

    @Test
    @DisplayName("两个字正好是整个病名时仍然豁免：长文本「乙肝」召回「乙肝」")
    void exactShortNameStillBypassesGate() {
        // 与上一条同一条边界：不能因为「两个字太短」就把亲口说出的病名也拦掉。
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "乙肝", "乙肝病毒感染", "乏力、食欲减退、肝区不适")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        var text = "查出乙肝好多年了，最近总觉得累，吃饭没胃口，"
                + "一直在随访复查，想问问平时饮食该注意些什么";

        assertThat(service.retrieveWithSources(text).sources()).containsExactly("乙肝");
    }

    @Test
    @DisplayName("短主诉的密集命中不被密度门槛误杀")
    void denseShortComplaintStillRecalls() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "牙周炎", "牙菌斑", "牙龈红肿出血、牙齿松动")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        // 短句里连续命中「牙龈」「出血」「牙齿」三个词，密度天然高
        assertThat(service.retrieveWithSources("牙龈老是出血，牙齿有点松").sources())
                .containsExactly("牙周炎");
    }

    @Test
    @DisplayName("只否认、没承认的症状不走关键词兜底：否则会把刚排除的症状复活")
    void allDeniedMessageDoesNotFallBackToKeywords() {
        // 真实事故（2026-12-06）：第二轮对话「没有肿，也没受过伤，就是反复抱小孩之后开始的」
        // 在 1 万条病的库上召回了「新生儿缺氧缺血性脑病 / 早期乳腺癌 / 非典」。
        // 根因不是切词，是方向错了：患者这一轮什么都没承认，关键词路径却
        // 拿滑窗切出的「肿」「受过伤」去正文里撞，把否认过的症状又变成了候选。
        var denied = new NormalizedSymptom();
        denied.setSymptomId(27);
        denied.setSymptomName("局部肿胀");
        when(graphRetrievalService.retrieve(anyString()))
                .thenReturn(new GraphRetrievalService.Result(List.of(), List.of(denied),
                        List.of(), List.of()));
        // 关键：这个病的正文里真的含有那句话切出来的词，所以如果守卫不存在，
        // 关键词路径一定会把它捞进 sources。用例必须能复现「非法召回」，
        // 否则它只是在验证一个恒为空的路径（第一版就是这么写错的，控制实验直接抓出来）。
        // 用的是真实命中的词：那句话滑窗切出「就是」「反复」「开始」这类碎片，
        // 它们在全量库的长篇疾病描述里必然存在 —— 这才是噪声召回的真正机制，
        // 跟「肿」这个单字反而无关（单字切不出来）。
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "新生儿缺氧缺血性脑病", "围产期缺氧", "就是反复开始的反应差与惊厥")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        var retrieved = service.retrieveWithSources("没有肿，也没受过伤，就是反复抱小孩之后开始的");

        assertThat(retrieved.sources()).isEmpty();
        assertThat(retrieved.context()).isEmpty();
    }

    @Test
    @DisplayName("导入层的百科长文不参与正文匹配：两字碎片撞不上就当没命中")
    void importedIllnessDoesNotMatchOnArticleBody() {
        // 真实事故（2026-12-06）：第二轮追问召回了「新生儿缺氧缺血性脑病 / 早期乳腺癌 / 非典」。
        // 导入层的 cause 字段是一两千字的百科文章，里面「就是」「反复」「开始」这种
        // 两字碎片必然存在 —— 拿滑窗词去撞它，撞上不等于在说这个病。
        when(graphRetrievalService.retrieve(anyString()))
                .thenReturn(GraphRetrievalService.Result.empty());
        var imported = illness(1, "新生儿缺氧缺血性脑病", "围产期缺氧", "就是反复开始的反应差与惊厥");
        imported.setDataSource("imported");
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(imported));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        assertThat(service.retrieveWithSources("没有肿，也没受过伤，就是反复抱小孩之后开始的")
                .sources()).isEmpty();
    }

    @Test
    @DisplayName("导入层的病名命中也算：患者亲口说出「痛风」要能召回")
    void importedIllnessStillMatchesOnItsName() {
        // 上一条的反面：限制只针对正文，不能把「导入病永远召不回来」写成副作用。
        when(graphRetrievalService.retrieve(anyString()))
                .thenReturn(GraphRetrievalService.Result.empty());
        var imported = illness(1, "痛风", "尿酸代谢异常", "关节红肿热痛");
        imported.setDataSource("imported");
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(imported));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        assertThat(service.retrieveWithSources("我爸爸查出痛风好几年了，想问下饮食要注意什么")
                .sources()).containsExactly("痛风");
    }

    @Test
    @DisplayName("零命中时 sources 为空列表，不返回 null")
    void emptyHitYieldsEmptySources() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of());
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        var retrieved = service.retrieveWithSources("感冒");
        assertThat(retrieved.context()).isEmpty();
        assertThat(retrieved.sources()).isEmpty();
    }

    @Test
    @DisplayName("名称命中权重高于正文命中：即使正文里出现多次也排不到前面")
    void nameHitOutranksBodyHit() {
        // id=2 只在 symptom 里含「咳嗽」；id=1 在 name 里含「咳嗽」
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(2, "扁桃体炎", "细菌感染", "咳嗽、咽痛"),
                illness(1, "咳嗽变异性哮喘", "气道高反应", "干咳")
        ));

        var context = service.retrieve("咳嗽怎么办");

        // 名字里带「咳嗽」的必须排在前面
        assertThat(context.indexOf("咳嗽变异性哮喘"))
                .isLessThan(context.indexOf("扁桃体炎"));
    }

    @Test
    @DisplayName("Top3 截断：召回 5 条只注入 3 条")
    void topThreeIsEnforced() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "感冒甲", "病毒感染", "发热"),
                illness(2, "感冒乙", "病毒感染", "发热"),
                illness(3, "感冒丙", "病毒感染", "发热"),
                illness(4, "感冒丁", "病毒感染", "发热"),
                illness(5, "感冒戊", "病毒感染", "发热")
        ));

        var context = service.retrieve("感冒");

        // 五条都含「感冒」，截断后必须只剩三条
        var hits = context.split("## 疾病：", -1).length - 1;
        assertThat(hits).isEqualTo(3);
    }

    @Test
    @DisplayName("零命中时不调用格式化，返回空上下文")
    void emptyCandidatesYieldEmptyContext() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of());
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        assertThat(service.retrieve("感冒")).isEmpty();
    }

    @Test
    @DisplayName("全是停用词的问题不会去查数据库 —— 省掉一次白发查询")
    void onlyStopWordsSkipsRecall() {
        // 「怎么办」「什么」「请问」都在 STOP_WORDS 里
        service.retrieve("怎么办");

        verifyNoInteractions(strategy);
    }

    @Test
    @DisplayName("纯数字串被过滤，不会当成关键词去 LIKE 数字")
    void digitsOnlyTokensAreDropped() {
        // 「12345」被 isAllDigits 过滤；只剩「感冒」
        service.retrieve("12345 感冒");

        verify(strategy).recallIllnesses(anyList(), anyInt());
    }

    @Test
    @DisplayName("药品与疾病分别召回、分别截断")
    void illnessesAndMedicinesAreRecalledSeparately() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "感冒", "病毒感染", "发热")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of(
                medicine(1, "感冒灵", "感冒 发热", "解热镇痛")));

        var context = service.retrieve("感冒");

        assertThat(context).contains("## 疾病：感冒");
        assertThat(context).contains("## 药品：感冒灵");
    }

    @Test
    @DisplayName("格式化输出包含给 LLM 的关键字段，缺字段不能让模型瞎猜")
    void formattedOutputCarriesKeyFields() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(1, "病毒性感冒", "病毒感染引起", "发热、咳嗽")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        var context = service.retrieve("感冒");

        assertThat(context).contains("病因");
        assertThat(context).contains("症状");
        assertThat(context).contains("病毒感染引起");
    }

    @Test
    @DisplayName("检索策略来自注入的实现 —— 换实现不用改这里")
    void strategyIsInjectedNotHardcoded() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of());
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        service.retrieve("感冒");

        verify(strategy).recallIllnesses(anyList(), anyInt());
        verify(strategy).recallMedicines(anyList(), anyInt());
    }

    @Test
    @DisplayName("召回上限传给策略，不是无限拉")
    void recallLimitIsPassedDown() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of());
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());

        service.retrieve("感冒");

        // RECALL_LIMIT = 50
        verify(strategy).recallIllnesses(anyList(), org.mockito.ArgumentMatchers.eq(50));
    }

    @Test
    @DisplayName("关联药品要补齐再进上下文：召回实体自带的 medicines 永远是 null")
    void medicinesAreAttachedBeforeFormatting() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(7, "扁桃体炎", "细菌感染", "咽痛发热")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());
        when(relMapper.findMedicinesByIllnessId(7)).thenReturn(List.of(
                medicine(3, "阿莫西林", "抗生素", "用于细菌感染")));

        var context = service.retrieve("扁桃体炎");

        // 这条断言之所以必要：medicines 是 @TableField(exist = false) 的关联字段，
        // 召回拿到的实体里它恒为 null。不补就得靠「碰巧有人填过它」，
        // 而唯一填它的 IllnessService.getById 挂在已删除的疾病详情页上。
        assertThat(context).contains("关联药品").contains("阿莫西林");
        verify(relMapper).findMedicinesByIllnessId(7);
    }

    @Test
    @DisplayName("关联表查失败只少一段上下文，不能把整轮问诊带挂")
    void relLookupFailureIsSwallowed() {
        when(strategy.recallIllnesses(anyList(), anyInt())).thenReturn(List.of(
                illness(7, "扁桃体炎", "细菌感染", "咽痛发热")));
        when(strategy.recallMedicines(anyList(), anyInt())).thenReturn(List.of());
        when(relMapper.findMedicinesByIllnessId(7)).thenThrow(new RuntimeException("connection reset"));

        var context = service.retrieve("扁桃体炎");

        assertThat(context).contains("扁桃体炎").doesNotContain("关联药品");
    }
}
