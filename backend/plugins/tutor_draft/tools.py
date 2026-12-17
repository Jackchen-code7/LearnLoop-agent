"""E1 工具：草稿检查（对外）+ 记录读取（组内）。"""

from core.host import Tool, ToolResult, ToolSpec

from .service import review as review_service
from .service import store as store_service
from .service.errors import TutorDraftError

_DRAFT_ERRORS = [
    "TUTOR_DRAFT_LEVEL_TOO_LOW",
    "TUTOR_DRAFT_ASSIGNMENT_NOT_FOUND",
    "TUTOR_DRAFT_STEP_NOT_FOUND",
    "TUTOR_DRAFT_EMPTY_BODY",
    "TUTOR_DRAFT_DB_FAILED",
    "INTERNAL",
]


def _failure(exc: Exception) -> ToolResult:
    if isinstance(exc, TutorDraftError):
        return ToolResult.failure(exc.code, exc.detail)
    return ToolResult.failure("INTERNAL", f"{type(exc).__name__}: {exc}")


class ReviewDraftTool(Tool):
    spec = ToolSpec(
        name="tutor_review_draft",
        description=(
            "检查学生在某一步骤提交的草稿（要求当前帮助级别 L3 及以上），只返回问题清单与追问，"
            "不返回改写后的草稿；每次提交只追加记录，不修改历史草稿。"
        ),
        schema={
            "type": "object",
            "properties": {
                "assignment_id": {"type": "string", "description": "作业 id"},
                "step_seq": {"type": "integer", "description": "步骤序号"},
                "body": {"type": "string", "description": "学生草稿内容"},
            },
            "required": ["assignment_id", "step_seq", "body"],
        },
        timeout_ms=30000,
        max_retry=0,
        error_codes=_DRAFT_ERRORS,
        idempotent=False,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = review_service.review_draft(
                kwargs.get("assignment_id"),
                kwargs.get("step_seq"),
                kwargs.get("body"),
            )
            return ToolResult.success(
                data,
                summary=(
                    f"草稿检查：{len(data['problems'])} 个问题、"
                    f"{len(data['questions'])} 个追问"
                ),
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class ListRecordsTool(Tool):
    spec = ToolSpec(
        name="tutor_draft_list_records",
        description="【作业辅导组内】读取草稿检查历史记录（只读，按提交时间升序）。",
        schema={
            "type": "object",
            "properties": {
                "assignment_id": {"type": "string", "description": "作业 id"},
                "step_seq": {"type": "integer", "description": "可选：只查某一步骤"},
            },
            "required": ["assignment_id"],
        },
        timeout_ms=10000,
        max_retry=0,
        error_codes=["TUTOR_DRAFT_DB_FAILED", "INTERNAL"],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            records = store_service.list_records(
                kwargs.get("assignment_id"), kwargs.get("step_seq")
            )
            return ToolResult.success({"records": records}, summary=f"草稿记录 {len(records)} 条")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


TOOLS = [ReviewDraftTool(), ListRecordsTool()]
