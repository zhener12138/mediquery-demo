package com.mediquery.module.knowledge.service;

import com.mediquery.module.knowledge.dto.DiseaseSymptomEdge;
import com.mediquery.module.knowledge.dto.SymptomHit;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * 分层排序的单元测试。
 *
 * <p>为什么要把这几条钉死在测试里：这两种错误都不会报错，只会让结果变差 ——
 * 一个是「导入疾病靠一个通用症状顶掉人工精修的病」，另一个是
 * 「导入疾病只要命中一个症状就能上榜」。上一轮扩库时两者都真实发生过，
 * 表现是「我最近总睡不着」排成「肝炎后综合征 / 甲醇中毒 / 羰基镍中毒」。
 *
 * <p>不连数据库：{@link DiseaseScorer} 是无状态的纯函数，
 * 用构造出来的边就能说清楚规则。真正「灌了 8826 个病之后还准不准」
 * 由端到端探针验证，两条路各管一件事。
 */
class DiseaseScorerTest {

    private static DiseaseSymptomEdge edge(int illnessId, int symptomId, double weight,
                                          String source, boolean cardinal) {
        var e = new DiseaseSymptomEdge();
        e.setIllnessId(illnessId);
        e.setIllnessName("病" + illnessId);
        e.setSymptomId(symptomId);
        e.setWeight(BigDecimal.valueOf(weight));
        e.setDataSource(source);
        e.setIsCardinal(cardinal);
        e.setIsRedFlag(false);
        return e;
    }

    private static List<String> names(List<SymptomHit> hits) {
        return hits.stream().map(SymptomHit::getIllnessName).toList();
    }

    /** 所有症状 idf 相同，方便把注意力放在分层规则上。 */
    private static final Map<Integer, Double> FLAT = Map.of(1, 1.0, 2, 1.0, 3, 1.0);

    @Test
    @DisplayName("导入疾病分数更高也排在人工精修之后")
    void curatedOutranksImportedEvenWithLowerScore() {
        // 人工病：一条 0.60 的边 → 0.60 分
        // 导入病：同症状权重 1.00，且命中两个症状 → 2.00 分，明显更高
        var edges = List.of(
                edge(100, 1, 0.60, "curated", true),
                edge(200001, 1, 1.00, "imported", false),
                edge(200001, 2, 1.00, "imported", false));

        var ranked = DiseaseScorer.score(edges, FLAT, 3);

        assertThat(names(ranked)).containsExactly("病100", "病200001");
    }

    @Test
    @DisplayName("导入疾病只命中一个泛症状就不上榜")
    void importedNeedsAtLeastTwoHits() {
        // FLAT 里 idf 全是 1.0：单条边贡献 1.00，低于 IMPORTED_STRONG_WEIGHT(1.5)，
        // 所以「只命中一个」的导入病仍然被挡 —— 这正是防「失眠」这类泛症状的原意。
        var edges = List.of(
                edge(200001, 1, 1.00, "imported", false),
                edge(200002, 1, 1.00, "imported", false),
                edge(200002, 2, 1.00, "imported", false));

        var ranked = DiseaseScorer.score(edges, FLAT, 3);

        assertThat(names(ranked)).containsExactly("病200002");
    }

    @Test
    @DisplayName("导入疾病命中一个「高度特异」的症状就放行：数量不等于线索价值")
    void importedSingleSpecificSymptomPasses() {
        // 复现「乳房摸到一个硬块」：只命中「乳房肿块」一条，
        // 但它只挂在 37/8826 个病上，idf 6.45 —— 这种单一线索比
        // 命中两个「失眠」「乏力」之类的泛症状有用得多。
        var idf = Map.of(1, 6.45, 2, 1.09, 3, 1.09);
        var edges = List.of(
                // 病 200001 只命中一个特异症状 → 应该放行
                edge(200001, 1, 1.00, "imported", false),
                // 病 200002 命中两个泛症状 → 也放行，但分数（2.18）低于 6.45
                edge(200002, 2, 1.00, "imported", false),
                edge(200002, 3, 1.00, "imported", false));

        var ranked = DiseaseScorer.score(edges, idf, 3);

        assertThat(names(ranked))
                .as("单条特异症状的导入病必须能上榜，否则「乳房硬块」这类主诉会一条都召不回")
                .containsExactly("病200001", "病200002");
    }

    @Test
    @DisplayName("单条边贡献刚好卡在门槛上时放行，差一点就挡")
    void strongWeightThresholdIsInclusive() {
        // 门槛是 1.5（含）：idf 1.5 × weight 1.0 = 1.5 放行
        var passIdf = Map.of(1, 1.5);
        var passEdges = List.of(edge(200001, 1, 1.00, "imported", false));
        assertThat(names(DiseaseScorer.score(passEdges, passIdf, 3)))
                .containsExactly("病200001");

        // idf 1.49 差一点，挡掉
        var failIdf = Map.of(1, 1.49);
        assertThat(DiseaseScorer.score(passEdges, failIdf, 3)).isEmpty();
    }

    @Test
    @DisplayName("人工精修层为空时，导入层顶上兜底")
    void importedFillsInWhenCuratedIsEmpty() {
        var edges = List.of(
                edge(200001, 1, 1.00, "imported", false),
                edge(200001, 3, 1.00, "imported", false));

        var ranked = DiseaseScorer.score(edges, FLAT, 3);

        assertThat(names(ranked)).containsExactly("病200001");
    }

    @Test
    @DisplayName("人工层先出场：人工候选不足三个时由导入层补齐，且不超过 limit")
    void curatedComesFirstThenImportedFillsTheRest() {
        var edges = List.of(
                edge(100, 1, 0.90, "curated", true),
                edge(101, 2, 0.80, "curated", true),
                edge(200001, 1, 1.00, "imported", false),
                edge(200001, 2, 1.00, "imported", false));

        var ranked = DiseaseScorer.score(edges, FLAT, 3);

        assertThat(names(ranked)).hasSize(3);
        // 前两个必须是人工层，第三个才是导入层
        assertThat(names(ranked).subList(0, 2)).containsExactly("病100", "病101");
        assertThat(names(ranked).get(2)).isEqualTo("病200001");
    }

    @Test
    @DisplayName("否认为的症状不计分、也不计入命中数")
    void deniedSymptomIsNeitherScoredNorCounted() {
        var edges = List.of(
                edge(100, 1, 1.00, "curated", true),
                edge(100, 2, 1.00, "curated", false));

        var ranked = DiseaseScorer.score(edges, FLAT, List.of(2), 3);

        assertThat(ranked).hasSize(1);
        assertThat(ranked.get(0).getScore()).isEqualByComparingTo("1.000");
        assertThat(ranked.get(0).getCardinalHits()).isEqualTo(1);
        // 命中两个症状、其中一个被否认 → 只算一个
        assertThat(ranked.get(0).getHintCount()).isEqualTo(1);
    }

    @Test
    @DisplayName("导入层门槛把被否认的症状排除在外，不会凑数")
    void deniedSymptomDoesNotSatisfyTheImportedThreshold() {
        // 导入病命中 1 和 2，但 2 被否认 → 实际只算 1 个 → 不上榜
        var edges = List.of(
                edge(200001, 1, 1.00, "imported", false),
                edge(200001, 2, 1.00, "imported", false));

        var ranked = DiseaseScorer.score(edges, FLAT, List.of(2), 3);

        assertThat(ranked).isEmpty();
    }

    @Test
    @DisplayName("同分时按核心命中数、再按命中数、最后按 ID，顺序稳定")
    void tiesAreBrokenDeterministically() {
        var edges = List.of(
                edge(300, 1, 1.00, "curated", false),
                edge(200, 1, 1.00, "curated", true),
                edge(100, 1, 1.00, "curated", true),
                edge(400, 1, 1.00, "curated", false),
                edge(400, 2, 1.00, "curated", false));

        var ranked = DiseaseScorer.score(edges, FLAT, 10);

        // 100 与 200 都是「1 分 + 一个核心」→ 按 ID 升序；
        // 400 是「2 分 + 零核心」，分数最高，所以排最前。
        assertThat(names(ranked)).containsExactly("病400", "病100", "病200", "病300");
    }

    @Test
    @DisplayName("dataSource 为 null 时按人工精修对待（保守方向）")
    void unknownSourceIsTreatedAsCurated() {
        var edges = List.of(
                edge(100, 1, 1.00, null, false),
                edge(200001, 1, 1.00, "imported", false),
                edge(200001, 2, 1.00, "imported", false));

        var ranked = DiseaseScorer.score(edges, FLAT, 3);

        assertThat(names(ranked)).containsExactly("病100", "病200001");
    }
}
