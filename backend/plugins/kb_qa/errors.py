"""E6 错误码：前缀 KB_QA_。"""

from core.host import CAT_CAPABILITY, CAT_INPUT, CAT_QUALITY, ErrorInfo

ERRORS = {
    "KB_QA_EMPTY_QUESTION": ErrorInfo(CAT_INPUT, "问题不能为空"),
    "KB_QA_LLM_FAILED": ErrorInfo(CAT_CAPABILITY, "模型网关未配置或调用失败，请检查平台模型设置与密钥"),
    "KB_QA_COVERAGE_NONE": ErrorInfo(CAT_QUALITY, "知识库暂无覆盖（无覆盖时 kb_ask 一般以 covered=false 成功返回）"),
}
