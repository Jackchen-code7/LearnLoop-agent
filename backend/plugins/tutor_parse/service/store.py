"""作业记录持久化（仅本插件使用）。"""

import json

from core.host import db, new_id, utcnow

from ..models import TutorAssignment
from .errors import TutorParseError

_LEVELS = ("L1", "L2", "L3", "L4")


def _iso(dt):
    return dt.isoformat(timespec="seconds") if dt else None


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
