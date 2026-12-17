"""作业记录持久化（仅本插件使用）。"""

import json

from core.host import db, new_id, utcnow
from sqlalchemy import inspect, text

from ..models import TutorAssignment
from .errors import TutorParseError

_LEVELS = ("L1", "L2", "L3", "L4")
_TABLE = "plg_tutor_parse_assignment"
_OPTION_COLUMNS = ("web_search_enabled", "kb_expand_enabled")


def _iso(dt):
    return dt.isoformat(timespec="seconds") if dt else None


def _ensure_columns() -> None:
    """为已有数据库补齐作业级开关列（SQLite 无自动迁移）。

    db.create_all() 不会给已存在的表加列；旧库升级后首次读写作业时按需 ALTER。
    新库由 models 直接建出含列的表，这里会直接返回。
    """
    try:
        columns = {c["name"] for c in inspect(db.engine).get_columns(_TABLE)}
    except Exception:  # noqa: BLE001
        return
    missing = [name for name in _OPTION_COLUMNS if name not in columns]
    if not missing:
        return
    try:
        for name in missing:
            db.session.execute(
                text(f"ALTER TABLE {_TABLE} ADD COLUMN {name} BOOLEAN NOT NULL DEFAULT 0")
            )
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()


def _decode_parsed(raw: str) -> dict:
    try:
        data = json.loads(raw or "{}")
    except (json.JSONDecodeError, TypeError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    items = data.get("items") if isinstance(data.get("items"), list) else []
    constraints = data.get("constraints") if isinstance(data.get("constraints"), list) else []
    return {
        "items": [str(x) for x in items if str(x).strip()],
        "constraints": [str(x) for x in constraints if str(x).strip()],
    }


def serialize_assignment(row: TutorAssignment) -> dict:
    parsed = _decode_parsed(row.parsed)
    return {
        "id": row.id,
        "title": row.title,
        "raw_input": row.raw_input,
        "raw_kind": row.raw_kind,
        "parsed": parsed,
        "assist_level": row.assist_level,
        "web_search_enabled": bool(getattr(row, "web_search_enabled", False)),
        "kb_expand_enabled": bool(getattr(row, "kb_expand_enabled", False)),
        "created_at": _iso(row.created_at),
        "updated_at": _iso(row.updated_at),
    }


def create_assignment(
    title: str,
    raw_input: str,
    raw_kind: str,
    items: list,
    constraints: list,
    assist_level: str = "L1",
) -> str:
    _ensure_columns()
    now = utcnow()
    level = assist_level if assist_level in _LEVELS else "L1"
    row = TutorAssignment(
        id=new_id(),
        title=str(title or "")[:200],
        raw_input=str(raw_input or ""),
        raw_kind=str(raw_kind or "text"),
        parsed=json.dumps(
            {"items": [str(x) for x in items], "constraints": [str(x) for x in constraints]},
            ensure_ascii=False,
        ),
        assist_level=level,
        web_search_enabled=False,
        kb_expand_enabled=False,
        created_at=now,
        updated_at=now,
    )
    try:
        db.session.add(row)
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorParseError("TUTOR_PARSE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return row.id


def get_assignment(assignment_id: str) -> dict:
    _ensure_columns()
    key = str(assignment_id or "").strip()
    try:
        row = db.session.get(TutorAssignment, key) if key else None
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorParseError("TUTOR_PARSE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    if row is None:
        raise TutorParseError("TUTOR_PARSE_ASSIGNMENT_NOT_FOUND", f"作业 {assignment_id} 不存在")
    return serialize_assignment(row)


def list_assignments(limit: int = 20, offset: int = 0) -> dict:
    _ensure_columns()
    try:
        query = db.session.query(TutorAssignment)
        total = query.count()
        rows = (
            query.order_by(TutorAssignment.created_at.desc(), TutorAssignment.id.desc())
            .offset(int(offset))
            .limit(int(limit))
            .all()
        )
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorParseError("TUTOR_PARSE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return {
        "items": [serialize_assignment(r) for r in rows],
        "total": int(total),
        "limit": int(limit),
        "offset": int(offset),
    }


def set_level(assignment_id: str, level: str) -> dict:
    _ensure_columns()
    key = str(assignment_id or "").strip()
    if level not in _LEVELS:
        raise TutorParseError("TUTOR_PARSE_BAD_INPUT", f"级别非法：{level}")
    try:
        row = db.session.get(TutorAssignment, key) if key else None
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorParseError("TUTOR_PARSE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    if row is None:
        raise TutorParseError("TUTOR_PARSE_ASSIGNMENT_NOT_FOUND", f"作业 {assignment_id} 不存在")
    old = row.assist_level
    now = utcnow()
    try:
        row.assist_level = level
        row.updated_at = now
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorParseError("TUTOR_PARSE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return {
        "assignment_id": row.id,
        "from_level": old,
        "to_level": level,
        "changed": old != level,
        "changed_at": _iso(now),
    }


def set_options(assignment_id: str, web_search_enabled, kb_expand_enabled) -> dict:
    """按作业保存两个独立开关；旧作业首次设置时也会补齐列。"""
    if not isinstance(web_search_enabled, bool) or not isinstance(kb_expand_enabled, bool):
        raise TutorParseError(
            "TUTOR_PARSE_BAD_INPUT", "web_search_enabled 与 kb_expand_enabled 必须为布尔值"
        )
    _ensure_columns()
    key = str(assignment_id or "").strip()
    try:
        row = db.session.get(TutorAssignment, key) if key else None
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorParseError("TUTOR_PARSE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    if row is None:
        raise TutorParseError("TUTOR_PARSE_ASSIGNMENT_NOT_FOUND", f"作业 {assignment_id} 不存在")
    now = utcnow()
    try:
        row.web_search_enabled = web_search_enabled
        row.kb_expand_enabled = kb_expand_enabled
        row.updated_at = now
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorParseError("TUTOR_PARSE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return {
        "assignment_id": row.id,
        "web_search_enabled": bool(row.web_search_enabled),
        "kb_expand_enabled": bool(row.kb_expand_enabled),
    }
