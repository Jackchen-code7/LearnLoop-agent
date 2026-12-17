"""E6 错误码：前缀 TUTOR_GUIDE_。"""

from core.host import CAT_CAPABILITY, CAT_INPUT, CAT_INTERNAL, ErrorInfo

ERRORS = {
    "TUTOR_GUIDE_BAD_LEVEL": ErrorInfo(CAT_INPUT, "帮助级别不合法，必须为 L1 / L2 / L3 / L4"),
    "TUTOR_GUIDE_ASSIGNMENT_NOT_FOUND": ErrorInfo(CAT_INPUT, "作业不存在或已被删除"),
    "TUTOR_GUIDE_STEP_NOT_FOUND": ErrorInfo(CAT_INPUT, "指定的步骤不存在，请先规划步骤"),
    "TUTOR_GUIDE_LLM_FAILED": ErrorInfo(
        CAT_CAPABILITY, "分级指导模型未配置或调用失败（L1 不需要模型，可先用 L1）"
    ),
    "TUTOR_GUIDE_WEAKPOINT_FAILED": ErrorInfo(CAT_INTERNAL, "弱项汇总失败，请稍后重试"),
    "TUTOR_GUIDE_DB_FAILED": ErrorInfo(CAT_INTERNAL, "级别留痕或弱项存储读写失败，请稍后重试"),
}
