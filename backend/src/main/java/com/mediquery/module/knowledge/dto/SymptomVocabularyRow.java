package com.mediquery.module.knowledge.dto;

import lombok.Data;

import java.math.BigDecimal;

/**
 * 症状词表的一行：{@code symptom} 与 {@code symptom_alias} 左连接后的扁平结果。
 *
 * <p>为什么把两张表拍平成一张：归一化的时候不关心「这个词是标准名还是口语说法」，
 * 只关心「输入里出现了什么词、它指向哪个症状、有多可信」。
 * 标准名以 weight=1.00 出现在同一张表里，用同一个匹配循环处理，
 * 省掉一条「先匹标准名、再匹别名」的分支 —— 那种分支最后一定会不一致。
 */
@Data
public class SymptomVocabularyRow {
    private Integer symptomId;
    private String symptomName;
    private String bodyPart;
    private String category;
    /** 实际参与匹配的文本：标准名本身，或某条别名 */
    private String matchText;
    /** 该说法指向这个症状的可信度 0.00-1.0 */
    private BigDecimal weight;
    /**
     * 这个症状是否被人工精修过的疾病引用（{@code illness.data_source = 'curated'}）。
     *
     * <p>归一化要分层：人工词表先匹配，导入词表捡剩下的位置。
     * 原因是实测出来的事故 —— 导入症状「口腔黏膜溃疡」有一条生成别名
     * 「嘴里长溃疡」，比人工「口腔溃疡」的「嘴里溃疡」长一个字，
     * 按「最长优先」先命中，于是「嘴里长了个溃疡」归一到导入症状、
     * 人工的「口腔溃疡」那条边从此再也拿不到这一句话。
     *
     * <p>这里用「被 curated 疾病引用」而不是「id 小于某个值」来判断，
     * 因为 id 段是导入时的实现细节，换个起始值就静默失效。
     */
    private Boolean curated;
}
