"""E6 错误码：前缀 TUTOR_DRAFT_。"""

from core.host import CAT_INPUT, CAT_INTERNAL, ErrorInfo

ERRORS = {
    "TUTOR_DRAFT_LEVEL_TOO_LOW": ErrorInfo(CAT_INPUT, "当前帮助级别低于 L3，不能提交草稿检查"),
    "TUTOR_DRAFT_ASSIGNMENT_NOT_FOUND": ErrorInfo(CAT_INPUT, "作业不存在或已被删除"),
    "TUTOR_DRAFT_STEP_NOT_FOUND": ErrorInfo(CAT_INPUT, "步骤不存在，请先规划步骤"),
    "TUTOR_DRAFT_EMPTY_BODY": ErrorInfo(CAT_INPUT, "草稿内容不能为空"),
    "TUTOR_DRAFT_DB_FAILED": ErrorInfo(CAT_INTERNAL, "草稿存储读写失败，请稍后重试"),
}
