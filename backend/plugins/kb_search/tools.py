"""E1 工具：kb_search（对外语义检索）。"""

from core.host import Tool, ToolResult, ToolSpec

from .service import search as search_service
from .service.search import SearchError


def _failure(exc: Exception) -> ToolResult:
    if isinstance(exc, SearchError):
        return ToolResult.failure(exc.code, exc.detail)
    return ToolResult.failure("INTERNAL", f"{type(exc).__name__}: {exc}")


class SearchTool(Tool):
    spec = ToolSpec(
        name="kb_search",
        description=(
            "在学生自己的知识库中做语义检索，返回最相关的文本片段及出处（provenance）与相关度分数。"
            "当问题需要引用知识库原文/资料来源时调用；无命中时返回空列表。"
        ),
        schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "检索问题或关键词"},
                "top_k": {
                    "type": "integer",
                    "description": "返回条数上限；缺省取设置 kb.top_k（1–50）",
                },
            },
            "required": ["query"],
        },
        timeout_ms=15000,
        max_retry=0,
        error_codes=["KB_SEARCH_EMPTY_QUERY", "KB_SEARCH_INDEX_EMPTY", "KB_SEARCH_EMBED_FAILED", "INTERNAL"],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = search_service.search(kwargs.get("query"), kwargs.get("top_k"))
            hits = data.get("hits") or []
            return ToolResult.success(data, summary=f"命中 {len(hits)} 条知识条目")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


TOOLS = [SearchTool()]
