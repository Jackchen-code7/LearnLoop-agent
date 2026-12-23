from core.host import DomainError, Tool, ToolResult, ToolSpec, get_logger

from .service.parser import parse


class ParseTool(Tool):
    spec = ToolSpec(
        name="ingest_parse",
        description="解析一份已上传的课件，返回标题、格式、带页码或段号的文本和质量告警。",
        schema={
            "type": "object",
            "properties": {"file_id": {"type": "string"}},
            "required": ["file_id"],
        },
        timeout_ms=120000,
        error_codes=[
            "INGEST_FILE_MISSING", "INGEST_UNSUPPORTED_FORM",
            "INGEST_PARSE_FAILED", "INGEST_EMPTY_CONTENT",
        ],
    )

    def run(self, ctx, **kwargs):
        try:
            data = parse(kwargs.get("file_id"))
        except DomainError as exc:
            return ToolResult.failure(exc.code, exc.message)
        except Exception:
            get_logger("ingest.parse").exception("读取课件失败")
            return ToolResult.failure("INGEST_PARSE_FAILED", "无法读取文件，请检查文件并重新上传")

        # 平台 observation 只保留短摘要。完整文本只在本次任务内交给下一步。
        if getattr(ctx, "task_type", None) == "ingest_document":
            ctx.ingest_parsed = data
        return ToolResult.success(data, summary=f"读取 {len(data['blocks'])} 个文本块")


TOOLS = [ParseTool()]
