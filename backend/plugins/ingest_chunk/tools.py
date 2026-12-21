from core.host import DomainError, Tool, ToolResult, ToolSpec, get_logger, get_setting, resolve_tool

from .service.chunker import build_chunks


class ChunkTool(Tool):
    spec = ToolSpec(
        name="ingest_chunk",
        description="将解析文本整理为带出处的知识库分块。仅传 file_id 时自动解析。",
        schema={
            "type": "object",
            "properties": {
                "file_id": {"type": "string"},
                "chunks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string"},
                            "provenance": {"type": "string"},
                        },
                        "required": ["text", "provenance"],
                    },
                },
            },
            "required": ["file_id"],
        },
        error_codes=[
            "INGEST_FILE_MISSING", "INGEST_UNSUPPORTED_FORM", "INGEST_PARSE_FAILED",
            "INGEST_EMPTY_CONTENT", "INGEST_CHUNK_FAILED",
        ],
        timeout_ms=120000,
    )

    def run(self, ctx, **kwargs):
        file_id = kwargs.get("file_id")
        if not isinstance(file_id, str) or not file_id.strip() or "#" in file_id:
            return ToolResult.failure("INGEST_FILE_MISSING", "请提供正确的上传文件标识")
        try:
            # 同一入库任务的前一步已完成解析。通过任务上下文传递原文，
            # 避免把整份文档再放进工具参数、事件历史及任务轨迹。
            cached = getattr(ctx, "ingest_parsed", None)
            if "chunks" in kwargs:
                blocks = kwargs["chunks"]
            elif cached is not None and ctx.params.get("file_id") == file_id:
                blocks = cached["blocks"]
            else:
                parsed = resolve_tool("ingest_parse").run(None, file_id=file_id)
                if not parsed.ok:
                    return parsed
                blocks = parsed.data["blocks"]
            chunks, locations = build_chunks(
                file_id, blocks,
                get_setting("ingest.chunk_target_chars", 800),
                get_setting("ingest.chunk_max_chars", 1500),
            )
        except DomainError as exc:
            return ToolResult.failure(exc.code, exc.message)
        except Exception:
            get_logger("ingest.chunk").exception("课件分块失败")
            return ToolResult.failure("INGEST_CHUNK_FAILED", "请检查分块设置与文本内容后重试")

        if getattr(ctx, "task_type", None) == "ingest_document":
            ctx.ingest_chunked = (chunks, locations)
        data = {"chunks": chunks, "count": len(chunks)}
        return ToolResult.success(data, summary=f"整理为 {len(chunks)} 个知识块")


TOOLS = [ChunkTool()]
