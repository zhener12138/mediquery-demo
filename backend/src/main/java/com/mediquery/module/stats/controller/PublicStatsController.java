package com.mediquery.module.stats.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.mediquery.common.dto.Result;
import com.mediquery.module.consultation.entity.Consultation;
import com.mediquery.module.consultation.entity.ConsultationStatus;
import com.mediquery.module.consultation.mapper.ConsultationMapper;
import com.mediquery.module.consultation.security.ConsultationGuard;
import com.mediquery.module.illness.entity.Illness;
import com.mediquery.module.illness.mapper.IllnessMapper;
import com.mediquery.module.medicine.entity.Medicine;
import com.mediquery.module.medicine.mapper.MedicineMapper;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 公开统计接口：给首页展示「知识库攒了多少东西」，顺带给已登录用户看一眼自己的问诊次数。
 *
 * <p>口径分两类，<b>不能混着展示</b>：
 * <ul>
 *   <li>{@code illnessCount} / {@code medicineCount} —— 知识库规模，全站共享，匿名也能看；</li>
 *   <li>{@code myConsultationCount} —— <b>当前登录用户自己</b>完成的问诊数，
 *       只在带有效令牌时返回，匿名请求里没有这个键。</li>
 * </ul>
 *
 * <h3>为什么还要保留 {@code consultationCount}</h3>
 *
 * <p>它是全库累计完成数。这个数字本身是真实的，但它<b>不属于任何一个用户</b>——
 * 2026-12-06 出过一次真事故：首页把它渲染成「已完成 N 次问诊」放在 CTA 下面，
 * 一个刚注册、一次都没聊过的账号看到「已完成 3 次问诊」，直接判定成数据紊乱。
 * 那不是数字错了，是口径贴到了错误的语义上。
 *
 * <p>所以：{@code consultationCount} 保留（给运维/文档看规模趋势、也被 CORS 预检测试当靶子），
 * 前端首页<b>不再拿它当「你的问诊次数」</b>；用户自己的数字走 {@code myConsultationCount}。
 *
 * <p>为什么不复用后台大屏接口：那个带 {@code hasRole('ADMIN')}，未登录访客会被 403，
 * 而首页是公开页。
 *
 * <p>几个计数都是走索引的 {@code count}，不做全表扫；{@code myConsultationCount}
 * 命中 {@code idx_patient_status(patient_id, status)}，属于覆盖索引查询。
 */
@Tag(name = "公开统计")
@RestController
@RequestMapping("/api/v1/stats")
public class PublicStatsController {

    private final ConsultationMapper consultationMapper;
    private final IllnessMapper illnessMapper;
    private final MedicineMapper medicineMapper;

    public PublicStatsController(ConsultationMapper consultationMapper, IllnessMapper illnessMapper,
                                 MedicineMapper medicineMapper) {
        this.consultationMapper = consultationMapper;
        this.illnessMapper = illnessMapper;
        this.medicineMapper = medicineMapper;
    }

    /**
     * 公开展示统计。
     *
     * @param authentication 由 Spring Security 注入。本端点是 {@code permitAll}，
     *                       匿名访问时拿到的是 {@code AnonymousAuthenticationToken}，
     *                       {@link ConsultationGuard#currentUserId} 对它返回 {@code null}，
     *                       于是 {@code myConsultationCount} 整条不出现——不是返回 0，
     *                       因为「没登录」和「登录了但没问诊过」是两件事。
     */
    @Operation(summary = "公开展示统计")
    @GetMapping
    public Result<Map<String, Object>> stats(Authentication authentication) {
        // LinkedHashMap 保证前端拿到的字段顺序稳定，调试时好读
        Map<String, Object> data = new LinkedHashMap<>();

        // 全库累计（口径是「全站」，前端不得当作个人数字展示）
        data.put("consultationCount", consultationMapper.selectCount(
                new LambdaQueryWrapper<Consultation>()
                        .eq(Consultation::getStatus, ConsultationStatus.COMPLETED)));

        Integer userId = ConsultationGuard.currentUserId(authentication);
        if (userId != null) {
            data.put("myConsultationCount", consultationMapper.selectCount(
                    new LambdaQueryWrapper<Consultation>()
                            .eq(Consultation::getPatientId, userId)
                            .eq(Consultation::getStatus, ConsultationStatus.COMPLETED)));
        }

        // 只统计已发布（status=1）的疾病，下架的不算数
        data.put("illnessCount", illnessMapper.selectCount(
                new LambdaQueryWrapper<Illness>().eq(Illness::getStatus, 1)));
        data.put("medicineCount", medicineMapper.selectCount(
                new LambdaQueryWrapper<Medicine>().eq(Medicine::getStatus, 1)));
        data.put("serverTime", LocalDateTime.now());
        return Result.success(data);
    }
}
