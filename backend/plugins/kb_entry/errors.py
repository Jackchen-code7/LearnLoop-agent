"""E6 错误码：前缀 KB_ENTRY_。"""

from core.host import CAT_INPUT, ErrorInfo

ERRORS = {
    "KB_ENTRY_BAD_PARAMS": ErrorInfo(CAT_INPUT, "接口查询参数或请求体不合法，请按接口文档修正"),
}
