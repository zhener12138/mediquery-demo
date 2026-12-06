package com.mediquery.module.knowledge.dto;

import lombok.Data;

import java.math.BigDecimal;

/**
 * 症状反向召回的一行：疾病本体 + 聚合分数。
 *
 * <p>{@code score} 是 {@code SUM(weight)}，用来粗排；
 * {@code cardinalHits} 是命中几个核心症状，同分时它决定先后 ——
 * 「命中两个核心症状」比「命中五个边缘症状」更像这个病，光看 weight 总和看不出来。
 *
 * <p>{@code hasRedFlag} 单独带出，不参与打分。理由见 mapper 里的注释：
 * 红旗是「要不要立刻就医」，不是「更像哪种病」。
 */
@Data
public class SymptomHit {
    private Integer illnessId;
    private String illnessName;
    private Integer categoryId;
    private String cause;
    private String symptom;
    private String specialSymptom;
    /** SUM(weight)，粗排用 */
    private BigDecimal score;
    /** MAX(is_red_flag) */
    private Boolean hasRedFlag;
    /** 命中几个核心症状 */
    private Integer cardinalHits;
    /** 疾病的数据来源：curated / imported，排序时用于分层 */
    private String dataSource;
    /**
     * 命中几个不同症状（未计分的不算）。
     *
     * <p>与 {@code cardinalHits} 不是一回事：那个只数「核心症状」，
     * 这个是数「到底有几个不同依据」。
     */
    private Integer hintCount = 0;

    /**
     * 单条症状边贡献的最高分（weight × idf），导入层放行时用。
     *
     * <p>为什么不能只看 {@link #hintCount}：数量说明「有几个线索」，
     * 区分度说明「这条线索有多值钱」。实测「乳房摸到一个硬块」只命中
     * 「乳房肿块」一条，但它只挂在 37 个病上（idf 6.45）——
     * 按数量判会被整层过滤掉，按区分度判就该放行。
     */
    private double topWeight;
}
