package com.mediquery.module.stats.controller;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.mediquery.module.consultation.entity.Consultation;
import com.mediquery.module.consultation.entity.ConsultationStatus;
import com.mediquery.module.consultation.mapper.ConsultationMapper;
import com.mediquery.security.JwtUtil;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

import java.time.LocalDateTime;
import java.util.Map;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * {@code GET /api/v1/stats} 的口径测试。
 *
 * <h3>这段测试在防什么</h3>
 *
 * <p>2026-12-06 的真实事故：首页把 <b>全库累计完成数</b> 渲染成「已完成 N 次问诊」
 * 放在 CTA 下面，一个刚注册、一次都没聊过的账号看到「已完成 3 次问诊」，
 * 直接反馈「数据紊乱」。数字本身是真的，错的是口径——全库数字被贴上了个人语义。
 *
 * <p>所以这条边界的契约是：
 * <ul>
 *   <li>匿名：只有知识库规模，<b>没有</b> {@code myConsultationCount} 这个键；</li>
 *   <li>已登录：有 {@code myConsultationCount}，且<b>只数自己</b>的单；</li>
 *   <li>新账号：{@code myConsultationCount} 必须是 <b>0 而不是缺失</b>——
 *       缺失会让前端整条不显示，用户看不到「你还没有问诊过」这个正确状态。</li>
 * </ul>
 *
 * <h3>为什么必须起真容器</h3>
 *
 * <p>匿名/已登录的差别完全由 Spring Security 的过滤器链与 {@code Authentication} 决定，
 * 直接 new 一个 Controller 调方法是测不到的——那样传什么都由测试自己说了算。
 * 这里用 {@code RANDOM_PORT} + 真 JWT，才证明「令牌真的被解析成了用户 ID」。
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:mediquery_stats;MODE=MySQL;DATABASE_TO_LOWER=TRUE;CASE_INSENSITIVE_IDENTIFIERS=TRUE;DB_CLOSE_DELAY=-1",
        "spring.datasource.username=sa",
        "spring.datasource.password=",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.sql.init.mode=always",
        // /stats 是 permitAll 的公开端点，但这里要同时验已登录分支，
        // 所以 CORS 白名单写清楚，避免预检差异干扰断言。
        "cors.allowed-origins=http://localhost:5173,http://127.0.0.1:5173"
})
class PublicStatsControllerTest {

    /** 老用户：有 2 张已完成的单。 */
    private static final long VETERAN = 101L;
    /** 新注册用户：一张单都没有 —— 就是这次事故里的那个账号。 */
    private static final long NEWCOMER = 102L;

    @Autowired
    private TestRestTemplate rest;

    @Autowired
    private ConsultationMapper consultationMapper;

    @Autowired
    private JwtUtil jwtUtil;

    @BeforeEach
    void seed() {
        // BlockAttackInnerInterceptor 会拦无 where 的全表删除，所以带一个恒真条件。
        consultationMapper.delete(Wrappers.<Consultation>lambdaQuery().gt(Consultation::getId, 0));

        completed(VETERAN, "咳嗽三天");
        completed(VETERAN, "胃疼");
        // 别人也有 3 张已完成的单：全库计数会带上它们，个人计数绝不能带
        completed(999L, "头痛");
        completed(999L, "牙疼");
        completed(998L, "腰疼");
        // 进行中的不算完成数，两边都不该被它影响
        inProgress(VETERAN, "还没聊完");
    }

    @Test
    @DisplayName("匿名访问：只有知识库规模，没有个人计数这个键")
    void anonymousRequestHasNoPersonalCount() {
        var data = getStats(null);

        assertTrue(data.containsKey("illnessCount"), "公开计数应当保留");
        assertTrue(data.containsKey("medicineCount"));
        assertTrue(data.containsKey("consultationCount"), "全库累计仍然对外，只是前端不再当个人数字用");
        assertFalse(data.containsKey("myConsultationCount"),
                "匿名请求不该出现个人计数——「没登录」和「登录了但 0 次」是两件事，不能都塌成 0");
    }

    @Test
    @DisplayName("老用户：个人计数只数自己的已完成单")
    void personalCountOnlyCountsOwnCompleted() {
        var data = getStats(tokenFor(VETERAN));

        assertEquals(5, intOf(data, "consultationCount"), "全库已完成 5 张（含别人的）");
        assertEquals(2, intOf(data, "myConsultationCount"),
                "本人只完成了 2 张：别人的 3 张不能算进来，进行中的那张也不能算");
    }

    @Test
    @DisplayName("新注册账号：个人计数是 0，而不是缺失")
    void newcomerSeesZeroNotNull() {
        var data = getStats(tokenFor(NEWCOMER));

        assertEquals(5, intOf(data, "consultationCount"));
        assertTrue(data.containsKey("myConsultationCount"), "新账号也必须拿到这个键，否则首页显示不了「你还没问诊过」");
        assertEquals(0, intOf(data, "myConsultationCount"), "一次都没聊过就是 0");
    }

    // ---------------------------------------------------------------- 辅助

    private Map<String, Object> getStats(String token) {
        var headers = new HttpHeaders();
        if (token != null) {
            headers.setBearerAuth(token);
        }
        ResponseEntity<Map> response = rest.exchange("/api/v1/stats", HttpMethod.GET,
                new HttpEntity<>(headers), Map.class);

        assertEquals(200, response.getStatusCode().value());
        assertNotNull(response.getBody());
        var data = response.getBody().get("data");
        assertNotNull(data, "响应体必须是 {code,message,data} 包装");
        @SuppressWarnings("unchecked")
        Map<String, Object> mapped = (Map<String, Object>) data;
        return mapped;
    }

    private String tokenFor(long userId) {
        // 走真实的 JwtUtil，而不是手搓一个 stub 令牌：这条测试要证明的正是
        // 「令牌被过滤器解析成 Long 类型的 details」这条真实链路。
        return jwtUtil.generateAccessToken(userId, "user" + userId, 0);
    }

    private static int intOf(Map<String, Object> data, String key) {
        var value = data.get(key);
        assertNotNull(value, key + " 不该缺失");
        return ((Number) value).intValue();
    }

    private void completed(long patientId, String chiefComplaint) {
        var c = new Consultation();
        c.setPatientId((int) patientId);
        c.setSessionId(UUID.randomUUID().toString());
        c.setChiefComplaint(chiefComplaint);
        c.setStatus(ConsultationStatus.COMPLETED);
        c.setSeverity(0);
        c.setSummaryStatus(0);
        c.setLastActiveAt(LocalDateTime.now());
        c.setClosedAt(LocalDateTime.now());
        c.setVersion(0);
        consultationMapper.insert(c);
    }

    private void inProgress(long patientId, String chiefComplaint) {
        var c = new Consultation();
        c.setPatientId((int) patientId);
        c.setSessionId(UUID.randomUUID().toString());
        c.setChiefComplaint(chiefComplaint);
        c.setStatus(ConsultationStatus.IN_PROGRESS);
        c.setSeverity(0);
        c.setSummaryStatus(0);
        c.setLastActiveAt(LocalDateTime.now());
        c.setVersion(0);
        consultationMapper.insert(c);
    }
}
