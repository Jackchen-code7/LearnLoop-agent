"""E6 错误码：前缀 TUTOR_PARSE_。"""

from core.host import CAT_CAPABILITY, CAT_INPUT, CAT_INTERNAL, ErrorInfo

ERRORS = {
    "TUTOR_PARSE_EMPTY_INPUT": ErrorInfo(CAT_INPUT, "作业要求内容为空，或文档/截图缺少文件"),
    "TUTOR_PARSE_BAD_INPUT": ErrorInfo(CAT_INPUT, "输入类型不合法，raw_kind 必须为 text / doc / image"),
    "TUTOR_PARSE_FILE_NOT_FOUND": ErrorInfo(CAT_INPUT, "上传的文件不存在或已被删除"),
    "TUTOR_PARSE_FAILED": ErrorInfo(CAT_INPUT, "作业要求解析失败，请检查内容或改为粘贴文字"),
    "TUTOR_PARSE_MULTIMODAL_MISSING": ErrorInfo(
        CAT_CAPABILITY, "未配置截图解析多模态模型，请改粘贴文字或先在设置中配置 tutor.multimodal_model"
    ),
    "TUTOR_PARSE_LLM_FAILED": ErrorInfo(CAT_CAPABILITY, "截图解析模型调用失败，请稍后重试或改粘贴文字"),
    "TUTOR_PARSE_ASSIGNMENT_NOT_FOUND": ErrorInfo(CAT_INPUT, "作业不存在或已被删除"),
    "TUTOR_PARSE_DB_FAILED": ErrorInfo(CAT_INTERNAL, "作业存储读写失败，请稍后重试"),
}
