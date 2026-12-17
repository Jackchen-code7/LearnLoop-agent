"""E1 工具：作业解析对外工具 + 组内内部工具（读写作业表）。"""

from core.host import Tool, ToolResult, ToolSpec

from .service import assignment as assignment_service
from .service import store as store_service
from .service.errors import TutorParseError

_PARSE_ERRORS = [
    "TUTOR_PARSE_EMPTY_INPUT",
    "TUTOR_PARSE_BAD_INPUT",
    "TUTOR_PARSE_FILE_NOT_FOUND",
    "TUTOR_PARSE_FAILED",
    "TUTOR_PARSE_MULTIMODAL_MISSING",
    "TUTOR_PARSE_LLM_FAILED",
    "TUTOR_PARSE_ASSIGNMENT_NOT_FOUND",
    "TUTOR_PARSE_DB_FAILED",
    "INTERNAL",
]


def _failure(exc: Exception) -> ToolResult:
    if isinstance(exc, TutorParseError):
        return ToolResult.failure(exc.code, exc.detail)
    return ToolResult.failure("INTERNAL", f"{type(exc).__name__}: {exc}")


class ParseAssignmentTool(Tool):
    spec = ToolSpec(
        name="tutor_parse_assignment",
        description=(
            "解析学生提交的作业要求（粘贴文本、文档或截图），拆出要求条目与约束并生成作业记录。"
            "提交作业要求时调用；截图需要已配置多模态模型，否则提示改粘贴文字。"
        ),
        schema={
            "type": "object",
            "properties": {
                "raw_input": {"type": "string", "description": "作业要求文本（文本输入时必填）"},
                "raw_kind": {
                    "type": "string",
                    "enum": ["text", "doc", "image"],
                    "description": "输入类型：text / doc / image",
                },
                "file_id": {
                    "type": "string",
                    "description": "上传文档或截图的文件 id（doc/image 时必填）",
                },
            },
            "required": ["raw_input", "raw_kind"],
        },
        timeout_ms=60000,
        max_retry=0,
        error_codes=_PARSE_ERRORS,
        idempotent=False,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = assignment_service.parse_assignment(
                raw_input=kwargs.get("raw_input"),
                raw_kind=kwargs.get("raw_kind"),
                file_id=kwargs.get("file_id"),
            )
            return ToolResult.success(
                data,
                summary=(
                    f"已解析作业：{len(data['items'])} 项要求、"
                    f"{len(data['constraints'])} 条约束（{data['assignment_id']}）"
                ),
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class GetAssignmentTool(Tool):
    spec = ToolSpec(
        name="tutor_parse_get_assignment",
        description="【作业辅导组内】按 assignment_id 读取作业记录（含解析后的 items/constraints 与当前级别）。",
        schema={
            "type": "object",
            "properties": {"assignment_id": {"type": "string", "description": "作业 id"}},
            "required": ["assignment_id"],
        },
        timeout_ms=10000,
        max_retry=0,
        error_codes=[
            "TUTOR_PARSE_ASSIGNMENT_NOT_FOUND",
            "TUTOR_PARSE_DB_FAILED",
            "INTERNAL",
        ],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = store_service.get_assignment(kwargs.get("assignment_id"))
            return ToolResult.success(data, summary=f"作业：{data.get('title', '')[:40]}")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class ListAssignmentsTool(Tool):
    spec = ToolSpec(
        name="tutor_parse_list_assignments",
        description="【作业辅导组内】分页列出作业记录（按创建时间倒序）。",
        schema={
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "每页条数（1–100，默认 20）"},
                "offset": {"type": "integer", "description": "偏移量（≥0，默认 0）"},
            },
        },
        timeout_ms=10000,
        max_retry=0,
        error_codes=["TUTOR_PARSE_DB_FAILED", "INTERNAL"],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            limit = kwargs.get("limit")
            offset = kwargs.get("offset")
            if limit is None:
                limit = 20
            if offset is None:
                offset = 0
            if isinstance(limit, bool) or isinstance(offset, bool):
                return ToolResult.failure("BAD_PARAMS", "limit / offset 必须为整数")
            limit, offset = int(limit), int(offset)
            if limit < 1 or limit > 100 or offset < 0:
                return ToolResult.failure("BAD_PARAMS", "limit 须在 1–100，offset 须 ≥ 0")
            data = store_service.list_assignments(limit=limit, offset=offset)
            return ToolResult.success(
                data, summary=f"共 {data['total']} 条作业，返回 {len(data['items'])} 条"
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class SetOptionsTool(Tool):
    spec = ToolSpec(
        name="tutor_parse_set_options",
        description="【作业辅导组内/接口】按作业保存两个独立开关：联网搜索与知识库扩充（默认关闭）。",
        schema={
            "type": "object",
            "properties": {
                "assignment_id": {"type": "string", "description": "作业 id"},
                "web_search_enabled": {
                    "type": "boolean",
                    "description": "空命中时是否启用联网搜索",
                },
                "kb_expand_enabled": {
                    "type": "boolean",
                    "description": "联网搜索结果是否写入知识库（需同时开启联网搜索才生效）",
                },
            },
            "required": ["assignment_id", "web_search_enabled", "kb_expand_enabled"],
        },
        timeout_ms=10000,
        max_retry=0,
        error_codes=[
            "TUTOR_PARSE_ASSIGNMENT_NOT_FOUND",
            "TUTOR_PARSE_BAD_INPUT",
            "TUTOR_PARSE_DB_FAILED",
            "INTERNAL",
        ],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = store_service.set_options(
                kwargs.get("assignment_id"),
                kwargs.get("web_search_enabled"),
                kwargs.get("kb_expand_enabled"),
            )
            return ToolResult.success(
                data,
                summary=(
                    f"开关已保存：联网搜索={'开' if data['web_search_enabled'] else '关'}，"
                    f"知识库扩充={'开' if data['kb_expand_enabled'] else '关'}"
                ),
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class SetLevelTool(Tool):
    spec = ToolSpec(
        name="tutor_parse_set_level",
        description="【作业辅导组内】更新作业当前帮助级别（仅持久化级别字段，留痕由 tutor.guide 负责）。",
        schema={
            "type": "object",
            "properties": {
                "assignment_id": {"type": "string", "description": "作业 id"},
                "level": {
                    "type": "string",
                    "enum": ["L1", "L2", "L3", "L4"],
                    "description": "帮助级别",
                },
            },
            "required": ["assignment_id", "level"],
        },
        timeout_ms=10000,
        max_retry=0,
        error_codes=[
            "TUTOR_PARSE_ASSIGNMENT_NOT_FOUND",
            "TUTOR_PARSE_BAD_INPUT",
            "TUTOR_PARSE_DB_FAILED",
            "INTERNAL",
        ],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = store_service.set_level(kwargs.get("assignment_id"), kwargs.get("level"))
            return ToolResult.success(
                data, summary=f"级别：{data['from_level']} → {data['to_level']}"
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


TOOLS = [
    ParseAssignmentTool(),
    GetAssignmentTool(),
    ListAssignmentsTool(),
    SetOptionsTool(),
    SetLevelTool(),
]
