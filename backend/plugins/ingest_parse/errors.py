"""解析器的 E6 错误和多个摄入工具共用的输入错误。"""

from core.host import CAT_INPUT, CAT_QUALITY, ErrorInfo, register_catalog

ERRORS = {
    "INGEST_PARSE_FAILED": ErrorInfo(CAT_INPUT, "解析失败，请检查文件格式、密码和解析依赖"),
}

# 加载器对 E6 校验完整插件前缀。契约中的组级码通过 Host API 统一登记。
register_catalog({
    "INGEST_FILE_MISSING": ErrorInfo(CAT_INPUT, "找不到原文件，请重新上传"),
    "INGEST_UNSUPPORTED_FORM": ErrorInfo(CAT_INPUT, "文件格式未启用，请检查资料摄入设置"),
    "INGEST_EMPTY_CONTENT": ErrorInfo(CAT_QUALITY, "未读到文字，请检查文件或先对扫描件做文字识别"),
}, source="ingest")
