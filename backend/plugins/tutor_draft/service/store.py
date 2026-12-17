"""草稿检查记录持久化（只追加，不修改历史记录）。"""

import json

from core.host import db, new_id, utcnow

from ..models import TutorDraftRecord
from .errors import TutorDraftError


def _iso(dt):
    return dt.isoformat(timespec="seconds") if dt else None


def append_record(assignment_id: str, step: dict, body: str, feedback: dict) -> dict:
    now = utcnow()
    row = TutorDraftRecord(
        id=new_id(),
        assignment_id=str(assignment_id or "").strip(),
        step_id=str((step or {}).get("id") or ""),
        step_seq=int((step or {}).get("seq") or 0),
        body=str(body or ""),
        feedback=json.dumps(
            {
                "problems": list((feedback or {}).get("problems") or []),
                "questions": list((feedback or {}).get("questions") or []),
            },
            ensure_ascii=False,
        ),
        submitted_at=now,
    )
    try:
        db.session.add(row)
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorDraftError("TUTOR_DRAFT_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return {
        "id": row.id,
        "assignment_id": row.assignment_id,
        "step_id": row.step_id,
        "step_seq": row.step_seq,
        "body": row.body,
        "feedback": feedback,
        "submitted_at": _iso(row.submitted_at),
    }


def list_records(assignment_id: str, step_seq=None) -> list[dict]:
    try:
        query = db.session.query(TutorDraftRecord)
        aid = str(assignment_id or "").strip()
        if aid:
            query = query.filter(TutorDraftRecord.assignment_id == aid)
        if step_seq is not None:
            query = query.filter(TutorDraftRecord.step_seq == int(step_seq))
        rows = query.order_by(TutorDraftRecord.submitted_at.asc(), TutorDraftRecord.id.asc()).all()
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorDraftError("TUTOR_DRAFT_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    items = []
    for row in rows:
        try:
            feedback = json.loads(row.feedback or "{}")
        except (json.JSONDecodeError, TypeError):
            feedback = {}
        if not isinstance(feedback, dict):
            feedback = {}
        items.append(
            {
                "id": row.id,
                "assignment_id": row.assignment_id,
                "step_id": row.step_id,
                "step_seq": row.step_seq,
                "body": row.body,
                "feedback": {
                    "problems": list(feedback.get("problems") or []),
                    "questions": list(feedback.get("questions") or []),
                },
                "submitted_at": _iso(row.submitted_at),
            }
        )
    return items
