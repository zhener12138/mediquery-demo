package com.mediquery.integration.ai;

import com.mediquery.module.illness.entity.Illness;
import com.mediquery.module.knowledge.service.GraphRetrievalService;
import com.mediquery.module.illness.service.IllnessService;
import com.mediquery.module.medicine.entity.Medicine;
import com.mediquery.module.medicine.service.MedicineService;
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
        service = new KnowledgeRetrievalService(strategy, relMapper, graphRetrievalService);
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
