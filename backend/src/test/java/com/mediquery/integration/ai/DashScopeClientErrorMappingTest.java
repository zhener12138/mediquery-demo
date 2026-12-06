package com.mediquery.integration.ai;

import com.alibaba.dashscope.common.Status;
import com.alibaba.dashscope.exception.ApiException;
import com.mediquery.common.exception.AiServiceException;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Method;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * {@code DashScopeClient.translate} 的错误分流。
 *
 * <p>为什么值得单独测：这个方法决定用户看到哪句话。
 * 2026-12-03 的真实事故是——模型输出被厂商侧内容审核拦下（`DataInspectionFailed`），
 * 而它当时落在 {@code upstream()} 兜底分支里，用户看到的是
 * 「AI 助手暂时无法回答，请稍后重试」，于是反复重发同一句话，每次都失败，
 * 完全不知道是被内容审核拦了。
 *
 * <p>用反射测私有方法而不是把它抽成 public：它是实现细节，
 * 对外只应该暴露 {@code chatWithHistoryStreaming} 这些语义化入口；
 * 抽公开会诱导别处直接调用它，反而把错误分流逻辑扩散出去。
 */
class DashScopeClientErrorMappingTest {

    private final DashScopeClient client = new DashScopeClient(null);

    /** 用给定的 statusCode / code / message 造一个厂商异常，再走真实的分流逻辑 */
    private AiServiceException translate(int httpStatus, String code, String message) throws Exception {
        var status = Status.builder()
                .statusCode(httpStatus)
                .code(code)
                .message(message)
                .requestId("req-for-test")
                .build();
        var apiException = new ApiException(status);

        Method m = DashScopeClient.class.getDeclaredMethod("translate", ApiException.class);
        m.setAccessible(true);
        return (AiServiceException) m.invoke(client, apiException);
    }

    @Test
    @DisplayName("内容审核拦截：如实告知被拦，而不是让用户「稍后重试」")
    void contentInspectionIsReportedAsRejection() throws Exception {
        var ex = translate(400, "DataInspectionFailed",
                "Output data may contain inappropriate content.");

        assertThat(ex.getUpstreamCode()).isEqualTo("DataInspectionFailed");
        assertThat(ex.getMessage())
                .as("必须说清是被内容审核拦下，且给出可操作的下一步")
                .contains("内容安全审核")
                .contains("换个说法")
                .doesNotContain("稍后重试");
        assertThat(ex.getUpstreamStatus()).as("不是限流，不该被标成可重试").isEqualTo(400);
    }

    @Test
    @DisplayName("内容审核的几种同义 code 都要识别，不能只认一个字符串")
    void allInspectionCodeVariantsAreRecognised() throws Exception {
        for (var code : new String[]{"DataInspectionFailed", "data_inspection_failed",
                "InputDataInspectionFailed", "InappropriateContent"}) {
            assertThat(translate(400, code, "blocked").getUpstreamCode())
                    .as("code=%s 应被识别为内容审核", code)
                    .doesNotContain("稍后重试");
            assertThat(AiServiceException.isContentInspectionCode(code)).isTrue();
        }
    }

    @Test
    @DisplayName("账号欠费：说清要充值，不能让用户对着「稍后重试」重发一下午")
    void arrearageIsReportedAsBillingProblem() throws Exception {
        // 实测 DashScope 欠费返回的是 400 + Arrearage（不是 403），
        // 日志原文：httpStatus=400 code=Arrearage msg=Access denied, please make sure
        // your account is in good standing.
        var ex = translate(400, "Arrearage",
                "Access denied, please make sure your account is in good standing.");

        assertThat(ex.getUpstreamCode()).isEqualTo("Arrearage");
        assertThat(ex.getMessage())
                .as("欠费是确定失败，文案必须指向「联系管理员充值」而不是「再试一次」")
                .contains("额度")
                .contains("充值")
                .doesNotContain("稍后重试");
        assertThat(ex.getUpstreamStatus()).as("不是限流，不该被标成可重试").isNotEqualTo(429);
    }

    @Test
    @DisplayName("欠费的几种同义 code 都要识别")
    void allArrearsCodeVariantsAreRecognised() throws Exception {
        for (var code : new String[]{"Arrearage", "AccountInArrears", "InvalidAccountStatus"}) {
            assertThat(AiServiceException.isArrearsCode(code))
                    .as("code=%s 应被识别为欠费", code)
                    .isTrue();
            assertThat(translate(403, code, "denied").getMessage())
                    .as("code=%s 带 403 时也不能被「模型未开通」先拦走", code)
                    .doesNotContain("稍后重试")
                    .doesNotContain("未开通");
        }
        assertThat(AiServiceException.isArrearsCode("Throttling.RateQuota")).isFalse();
        assertThat(AiServiceException.isArrearsCode(null)).isFalse();
    }

    @Test
    @DisplayName("限流仍然是可重试的，别被内容审核的改动带偏")
    void throttlingStaysRetryable() throws Exception {
        var ex = translate(429, "Throttling.RateQuota", "Requests rate limit exceeded");

        assertThat(ex.getUpstreamStatus()).isEqualTo(429);
        assertThat(ex.getMessage()).contains("稍后重试");
    }

    @Test
    @DisplayName("鉴权失败与模型未开通各自有专属文案")
    void authAndModelDeniedKeepTheirOwnMessages() throws Exception {
        assertThat(translate(401, "InvalidApiKey", "bad key").getMessage())
                .contains("鉴权失败");
        assertThat(translate(403, "AccessDenied", "denied").getMessage())
                .contains("未开通");
    }

    @Test
    @DisplayName("未知故障仍走兜底文案，且不把原文泄露给用户")
    void unknownFailureFallsBackWithoutLeaking() throws Exception {
        var ex = translate(500, "InternalError", "internal stack trace here");

        assertThat(ex.getMessage()).isEqualTo("AI 助手暂时无法回答，请稍后重试");
    }
}
