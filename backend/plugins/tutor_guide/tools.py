"""E1 工具：分级指导、弱项汇总（对外）+ 级别/弱项记录（组内）。"""

from core.host import Tool, ToolResult, ToolSpec

from .service import guide as guide_service
from .service import store as store_service
from .service import weakpoints as weakpoint_service
from .service.errors import TutorGuideError

_GUIDE_ERRORS = [
    "TUTOR_GUIDE_BAD_LEVEL",
    "TUTOR_GUIDE_ASSIGNMENT_NOT_FOUND",
    "TUTOR_GUIDE_STEP_NOT_FOUND",
    "TUTOR_GUIDE_LLM_FAILED",
    "TUTOR_GUIDE_WEAKPOINT_FAILED",
    "TUTOR_GUIDE_DB_FAILED",
    "INTERNAL",
]


def _failure(exc: Exception) -> ToolResult:
    if isinstance(exc, TutorGuideError):
        return ToolResult.failure(exc.code, exc.detail)
    return ToolResult.failure("INTERNAL", f"{type(exc).__name__}: {exc}")


class GuideTool(Tool):
    spec = ToolSpec(
        name="tutor_guide",
        description=(
            "按 L1–L4 帮助级别生成作业指导，返回级别、正文、allowed/forbidden 与 submittable。"
            "L1 只做确定性拼装不调用模型；L4 为模型生成的示范解答，submittable=false 且带「AI 生成，不可提交」。"
        ),
        schema={
            "type": "object",
            "properties": {
                "assignment_id": {"type": "string", "description": "作业 id"},
                "level": {
                    "type": "string",
                    "enum": ["L1", "L2", "L3", "L4"],
                    "description": "帮助级别",
                },
                "step_seq": {
                    "type": "integer",
                    "description": "可选：只针对某一步骤生成指导",
                },
            },
            "required": ["assignment_id", "level"],
        },
        timeout_ms=120000,
        max_retry=0,
        error_codes=_GUIDE_ERRORS,
        idempotent=False,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = guide_service.guide(
                kwargs.get("assignment_id"),
                kwargs.get("level"),
                kwargs.get("step_seq"),
            )
            content = str(data.get("content") or "")
            preview = " ".join(content.split())[:40]
            return ToolResult.success(
                data,
                summary=f"{data['level']} 指导：{preview}" + ("…" if len(content) > 40 else ""),
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class ExposeWeakpointsTool(Tool):
    spec = ToolSpec(
        name="tutor_expose_weakpoints",
        description=(
            "只读汇总作业辅导中暴露的薄弱点：草稿检查问题与未覆盖知识点。"
            "供复习功能（W5）拉取，不支持写入。"
        ),
        schema={
            "type": "object",
            "properties": {
                "since": {
                    "type": "string",
                    "description": "可选：ISO 时间，只返回 updated_at >= since 的弱项",
                },
            },
        },
        timeout_ms=15000,
        max_retry=0,
        error_codes=["TUTOR_GUIDE_WEAKPOINT_FAILED", "INTERNAL"],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = weakpoint_service.expose_weakpoints(kwargs.get("since"))
            count = len(data.get("weakpoints") or [])
            return ToolResult.success(data, summary=f"汇总弱项 {count} 条")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class SetLevelTool(Tool):
    spec = ToolSpec(
        name="tutor_guide_set_level",
        description="【作业辅导组内/接口】切换作业帮助级别；级别变化时写入级别留痕。",
        schema={
            "type": "object",
            "properties": {
                "assignment_id": {"type": "string", "description": "作业 id"},
                "level": {
                    "type": "string",
                    "enum": ["L1", "L2", "L3", "L4"],
                    "description": "帮助级别",
                },
                "reason": {"type": "string", "description": "可选：切换原因"},
            },
            "required": ["assignment_id", "level"],
        },
        timeout_ms=15000,
        max_retry=0,
        error_codes=_GUIDE_ERRORS,
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = guide_service.set_level(
                kwargs.get("assignment_id"), kwargs.get("level"), kwargs.get("reason") or ""
            )
            return ToolResult.success(
                data,
                summary=(
                    f"级别 {data['from_level']} → {data['level']}"
                    + ("（已留痕）" if data.get("logged") else "（级别未变化）")
                ),
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class LevelLogsTool(Tool):
    spec = ToolSpec(
        name="tutor_guide_level_logs",
        description="【作业辅导组内/接口】读取某作业的级别变更留痕（时间、旧级别、新级别、原因）。",
        schema={
            "type": "object",
            "properties": {"assignment_id": {"type": "string", "description": "作业 id"}},
            "required": ["assignment_id"],
        },
        timeout_ms=10000,
        max_retry=0,
        error_codes=_GUIDE_ERRORS,
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = guide_service.list_level_logs(kwargs.get("assignment_id"))
            return ToolResult.success(data, summary=f"级别留痕 {len(data.get('logs') or [])} 条")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class RecordWeakpointTool(Tool):
    spec = ToolSpec(
        name="tutor_guide_record_weakpoint",
        description="【作业辅导组内】记录/更新一条弱项（草稿检查问题由 tutor.draft 调用上报）。",
        schema={
            "type": "object",
            "properties": {
                "assignment_id": {"type": "string", "description": "作业 id"},
                "topic": {"type": "string", "description": "弱项内容"},
                "severity": {"type": "number", "description": "严重度 0–1，默认 0.6"},
                "ref": {"type": "string", "description": "定位引用，如 assignment_id#step=1"},
                "source": {"type": "string", "enum": ["homework", "review"]},
            },
            "required": ["assignment_id", "topic"],
        },
        timeout_ms=10000,
        max_retry=0,
        error_codes=[
            "TUTOR_GUIDE_WEAKPOINT_FAILED",
            "TUTOR_GUIDE_DB_FAILED",
            "INTERNAL",
        ],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = store_service.record_weakpoint(
                kwargs.get("assignment_id"),
                kwargs.get("topic"),
                kwargs.get("severity", 0.6),
                kwargs.get("ref") or "",
                kwargs.get("source") or "homework",
            )
            return ToolResult.success(data, summary=f"已记录弱项：{data['topic'][:40]}")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


TOOLS = [
    GuideTool(),
    ExposeWeakpointsTool(),
    SetLevelTool(),
    LevelLogsTool(),
    RecordWeakpointTool(),
]
