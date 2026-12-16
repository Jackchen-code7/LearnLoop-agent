"""E2 接口：本插件记录的只读查询。

注意接口前缀是 `/api/plugins/demo.full`——插件不得占用 `/api` 裸命名空间。
"""

from flask import Blueprint

from core.host import db

from .models import DemoNote

bp = Blueprint("demo_full_api", __name__, url_prefix="/api/plugins/demo.full")


@bp.get("/notes")
def list_notes():
    rows = (
        db.session.query(DemoNote)
        .order_by(DemoNote.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "ok": True,
        "count": len(rows),
        "items": [
            {
                "id": row.id,
                "task_id": row.task_id,
                "body": row.body,
                "created_at": row.created_at.isoformat(timespec="seconds") if row.created_at else None,
            }
            for row in rows
        ],
    }
