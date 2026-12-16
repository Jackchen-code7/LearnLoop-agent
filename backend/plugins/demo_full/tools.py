"""E1 工具（本插件的第二个工具，写自己的表）。"""

from core.host import DomainError, Tool, ToolResult, ToolSpec, db, new_id


class NoteTool(Tool):
    spec = ToolSpec(
        name="demo_full_note",
        description="把一段文字登记为本插件的记录（写入 plg_demo_full_note 表）。演示插件自建数据的写法。",
        schema={
            "type": "object",
            "properties": {
                "body": {"type": "string", "description": "要登记的文字"},
            },
            "required": ["body"],
        },
        timeout_ms=5000,
        error_codes=["DEMO_FULL_EMPTY_BODY", "DEMO_FULL_DB_FAILED"],
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        body = str(kwargs.get("body") or "").strip()
        if not body:
            return ToolResult.failure("DEMO_FULL_EMPTY_BODY", "body 为空")

        task_id = getattr(ctx, "task_id", None)
        try:
            # 包内相对导入：插件是被当作包加载的，不需要知道自己的绝对包名
            from .models import DemoNote

            note = DemoNote(id=new_id(), task_id=task_id, body=body[:2000])
            db.session.add(note)
            db.session.commit()
            return ToolResult.success(
                {"note_id": note.id, "length": len(body)},
                summary=f"已登记 1 条记录（{len(body)} 字）",
            )
        except DomainError:
            raise
        except Exception as exc:  # noqa: BLE001
            db.session.rollback()
            return ToolResult.failure("DEMO_FULL_DB_FAILED", str(exc))


TOOLS = [NoteTool()]
