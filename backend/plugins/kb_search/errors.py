"""E6 错误码：前缀 KB_SEARCH_。"""

from core.host import CAT_CAPABILITY, CAT_INPUT, ErrorInfo

ERRORS = {
    "KB_SEARCH_EMPTY_QUERY": ErrorInfo(CAT_INPUT, "检索问题不能为空"),
    "KB_SEARCH_INDEX_EMPTY": ErrorInfo(CAT_CAPABILITY, "知识库索引为空或不可用，请先写入内容或执行 kb_reindex"),
    "KB_SEARCH_EMBED_FAILED": ErrorInfo(CAT_CAPABILITY, "向量模型未配置或查询编码失败，请检查 kb.embedding_dir"),
}
