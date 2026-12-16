"""E6 错误码：前缀 KB_EMBED_。"""

from core.host import CAT_CAPABILITY, CAT_INPUT, ErrorInfo

ERRORS = {
    "KB_EMBED_EMPTY_CHUNKS": ErrorInfo(CAT_INPUT, "要写入的 chunks 为空，或其中某条 text 为空"),
    "KB_EMBED_BAD_PROVENANCE": ErrorInfo(CAT_INPUT, "provenance 格式不符合约定，或与 material_ref 不一致"),
    "KB_EMBED_FAILED": ErrorInfo(CAT_CAPABILITY, "向量模型未配置、加载失败或编码失败，请检查 kb.embedding_dir 与插件依赖"),
}
