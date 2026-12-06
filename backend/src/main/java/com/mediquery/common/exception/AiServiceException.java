package com.mediquery.common.exception;

/**
 * AI 服务异常：把 DashScope 的真实故障（限流/鉴权/欠费/超时）与「正常回答」区分开。
 *
 * <p>早期实现里 DashScopeClient 捕获所有异常后返回一句中文兜底文案，
 * HTTP 仍然是 200，前端会把「智能医生现在不在线」当成模型的正常回复渲染。
 * 这导致：① 用户无法区分故障与回答；② 运维不知道 AI 已经挂了；③ 无法告警。
 *
 * <p>本异常携带厂商错误码，前端可据此给出可操作提示（如「请求过于频繁，请稍后再试」）。
 */
public class AiServiceException extends RuntimeException {

    /** 厂商返回的状态码，0 表示未拿到（网络层失败） */
    private final int upstreamStatus;

    /** 厂商错误码，如 Throttling.RateQuota / InvalidApiKey / AccessDenied */
    private final String upstreamCode;

    public AiServiceException(int upstreamStatus, String upstreamCode, String message) {
        super(message);
        this.upstreamStatus = upstreamStatus;
        this.upstreamCode = upstreamCode;
    }

    public int getUpstreamStatus() { return upstreamStatus; }

    public String getUpstreamCode() { return upstreamCode; }

    /** 限流：可重试。detail 只用于服务端日志，不拼进用户可见文案 */
    public static AiServiceException rateLimited(String detail) {
        return new AiServiceException(429, "Throttling.RateQuota",
                "AI 助手当前请求较多，请稍后重试");
    }

    /** 鉴权失败：配置问题，不该重试 */
    public static AiServiceException authFailed(String code, String detail) {
        return new AiServiceException(401, code,
                "AI 服务鉴权失败，请检查 API Key 配置" + (detail == null ? "" : "（" + detail + "）"));
    }

    /** 模型未开通/无权限 */
    public static AiServiceException modelDenied(String model, String code) {
        return new AiServiceException(403, code,
                "AI 助手暂不可用（模型 " + model + " 未开通），请联系管理员");
    }

    /**
     * 内容审核拦截：厂商侧判定输入/输出含有违规内容，直接拒绝生成。
     *
     * <p>这不是故障，重试也不会变好 —— 同一句话再发一遍仍然是这个结果。
     * 早期实现把它并进 {@link #upstream}，用户看到的是「请稍后重试」，
     * 于是反复重发同一句话、每次都失败，却不知道到底哪里出了问题。
     *
     * <p>这里如实告诉用户「被内容审核拦下了」并给出改写建议，
     * 同时把厂商错误码留在 code 里供前端与运维分辨。
     */
    public static AiServiceException contentRejected(String code, String detail) {
        return new AiServiceException(400, code == null ? "DataInspectionFailed" : code,
                "这段话没有通过内容安全审核，AI 无法作答。可以换个说法、"
                        + "或用更中性的词描述你的情况后再试一次。");
    }

    /**
     * 账号欠费 / 额度耗尽：不可重试，需要人去充值。
     *
     * <p>和内容审核拦截是同一类问题：上游返回的是一个「确定失败」，
     * 但如果并进 {@link #upstream}，用户看到的是「请稍后重试」。
     * 实测欠费两小时里，每一次问诊都弹这句话，重试一百次也不会好。
     *
     * <p>这类故障只能由人处理，所以文案必须指向「联系管理员」而不是「再试一次」。
     */
    public static AiServiceException accountArrears(String code, String detail) {
        return new AiServiceException(402, code == null ? "Arrearage" : code,
                "AI 服务的账户额度已用完，暂时无法生成回复。"
                        + "请联系管理员充值后再试（不是网络问题，重试也不会恢复）。");
    }

    /**
     * 判断厂商错误码是否属于「账号欠费 / 额度耗尽」。
     *
     * <p>DashScope 用 {@code Arrearage}，阿里云其他产品偶尔用
     * {@code InvalidAccountStatus} / {@code AccountInArrears}，统一在这里识别。
     */
    public static boolean isArrearsCode(String code) {
        if (code == null) return false;
        var normalized = code.toLowerCase().replace("_", "").replace("-", "");
        return normalized.contains("arrearage")
                || normalized.contains("arrears")
                || normalized.contains("invalidaccountstatus");
    }

    /** 其他上游故障 */
    public static AiServiceException upstream(int status, String code, String message) {
        return new AiServiceException(status, code, "AI 助手暂时无法回答，请稍后重试");
    }

    /**
     * 判断厂商错误码是否属于「内容审核拦截」。
     *
     * <p>DashScope 这一类有多个同义 code（输入侧 / 输出侧 / 不同版本，
     * 还可能出现 {@code DataInspectionFailed} 与 {@code data_inspection_failed}
     * 这种下划线写法），统一在这里识别，免得翻译层散落一堆字符串比较。
     */
    public static boolean isContentInspectionCode(String code) {
        if (code == null) return false;
        // 去掉下划线与横线再比对：厂商同一个错误在不同版本里写法不一致
        var normalized = code.toLowerCase().replace("_", "").replace("-", "");
        return normalized.contains("datainspection")
                || normalized.contains("inappropriate")
                || normalized.contains("contentinspection");
    }
}
