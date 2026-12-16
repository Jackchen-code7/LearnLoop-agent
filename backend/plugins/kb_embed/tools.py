"""E1 工具：kb_embed 的对外工具与内部编码工具。

对外：kb_ingest_chunks、kb_reindex（W1 契约 1.1 / 1.4）。
内部：kb_embed_text（仅供 kb.search 编码查询向量）。
"""

from core.host import Tool, ToolResult, ToolSpec

from .service import ingest
from .service.ingest import IngestError


def _failure(exc: Exception) -> ToolResult:
    if isinstance(exc, IngestError):
        return ToolResult.failure(exc.code, exc.detail)
    return ToolResult.failure("KB_EMBED_FAILED", f"{type(exc).__name__}: {exc}")


class IngestChunksTool(Tool):
    spec = ToolSpec(
        name="kb_ingest_chunks",
        description=(
            "把一段资料（文档/视频/其他）的文本块写入知识库并建立向量索引。"
            "当需要向知识库新增可检索的知识内容时调用；同一 provenance 重复提交会被幂等跳过。"
        ),
        schema={
            "type": "object",
            "properties": {
                "material_ref": {"type": "string", "description": "资料标识（provenance 的前缀）"},
                "source_type": {
                    "type": "string",
                    "enum": ["document", "video", "other"],
                    "description": "来源类型",
                },
                "chunks": {
                    "type": "array",
                    "description": "文本块列表，每项含 text 与 provenance",
                    "items": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string", "description": "文本内容，不得为空"},
                            "provenance": {
                                "type": "string",
                                "description": "出处，形如 <material_ref>#page=12 / #t=183-215 / #chunk=3",
                            },
                        },
                        "required": ["text", "provenance"],
                    },
                },
            },
            "required": ["material_ref", "source_type", "chunks"],
        },
        timeout_ms=120000,
        max_retry=0,
        error_codes=["KB_EMBED_EMPTY_CHUNKS", "KB_EMBED_BAD_PROVENANCE", "KB_EMBED_FAILED", "BAD_PARAMS"],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = ingest.ingest_chunks(
                kwargs.get("material_ref"), kwargs.get("source_type"), kwargs.get("chunks")
            )
            return ToolResult.success(
                data,
                summary=f"入库 {data['indexed']} 条，跳过 {data['skipped']} 条",
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class ReindexTool(Tool):
    spec = ToolSpec(
        name="kb_reindex",
        description=(
            "重建知识库的向量索引。模型目录变更、向量缺失或需要全量重新编码时调用；"
            "force=true 全量重编码，否则只补齐缺失或维度/模型不符的向量。"
        ),
        schema={
            "type": "object",
            "properties": {
                "force": {"type": "boolean", "description": "是否全量重新编码（默认 false）"},
            },
        },
        timeout_ms=120000,
        max_retry=0,
        error_codes=["KB_EMBED_FAILED"],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = ingest.reindex(kwargs.get("force", False))
            return ToolResult.success(
                data,
                summary=f"重建完成：写入 {data['indexed']} 条向量，维度 {data['dim']}",
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class EmbedTextTool(Tool):
    spec = ToolSpec(
        name="kb_embed_text",
        description="【知识库组内部】把一段文本编码为归一化向量（kb.search 用它编码查询）。",
        schema={
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "is_query": {"type": "boolean"},
            },
            "required": ["text"],
        },
        timeout_ms=30000,
        max_retry=0,
        error_codes=["KB_EMBED_FAILED"],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = ingest.embed_text(kwargs.get("text"), bool(kwargs.get("is_query", True)))
            return ToolResult.success(
                data,
                summary=f"编码完成：{data['dim']} 维（模型 {data['model'] or '未知'}）",
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


TOOLS = [IngestChunksTool(), ReindexTool(), EmbedTextTool()]
