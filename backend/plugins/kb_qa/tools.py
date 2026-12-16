"""E1 工具：kb_ask（对外检索增强问答）。"""

from core.host import Tool, ToolResult, ToolSpec

from .service import qa as qa_service
from .service.qa import QaError


def _failure(exc: Exception) -> ToolResult:
    if isinstance(exc, QaError):
        return ToolResult.failure(exc.code, exc.detail)
    return ToolResult.failure("INTERNAL", f"{type(exc).__name__}: {exc}")


class AskTool(Tool):
    spec = ToolSpec(
        name="kb_ask",
        description=(
            "基于学生知识库回答一个问题，并返回可追溯的引用出处。"
            "当需要依据知识库内容作答且要求标注来源时调用；知识库没有覆盖时返回 covered=false，不编造答案。"
        ),
        schema={
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "要回答的问题"},
            },
            "required": ["question"],
        },
        timeout_ms=60000,
        max_retry=0,
        error_codes=[
            "KB_QA_EMPTY_QUESTION",
            "KB_QA_LLM_FAILED",
            "KB_QA_COVERAGE_NONE",
            "KB_SEARCH_INDEX_EMPTY",
            "KB_SEARCH_EMBED_FAILED",
            "KB_EMBED_FAILED",
            "INTERNAL",
        ],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = qa_service.answer(kwargs.get("question"))
            if data.get("covered"):
                summary = f"已回答，引用 {len(data.get('citations') or [])} 条"
            else:
                summary = "知识库暂无覆盖"
            return ToolResult.success(data, summary=summary)
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


TOOLS = [AskTool()]
