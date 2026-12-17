"""级别留痕与弱项记录持久化（仅 tutor.guide 使用）。"""

from datetime import datetime, timezone

from core.host import db, new_id, utcnow

from ..models import TutorLevelLog, TutorWeakpoint
from .errors import TutorGuideError


def _iso(dt):
    return dt.isoformat(timespec="seconds") if dt else None


def parse_since(value):
    """解析可选 ISO 时间过滤；格式非法抛 TUTOR_GUIDE_WEAKPOINT_FAILED。"""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise TutorGuideError(
            "TUTOR_GUIDE_WEAKPOINT_FAILED", f"since 时间格式非法：{text}"
        ) from exc
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def log_level_change(assignment_id: str, from_level: str, to_level: str, reason: str = "") -> dict:
    now = utcnow()
    row = TutorLevelLog(
        id=new_id(),
        assignment_id=str(assignment_id or "").strip(),
        from_level=str(from_level or ""),
        to_level=str(to_level or ""),
        reason=str(reason or "")[:200],
        changed_at=now,
    )
    try:
        db.session.add(row)
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorGuideError("TUTOR_GUIDE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return {
        "id": row.id,
        "assignment_id": row.assignment_id,
        "from_level": row.from_level,
        "to_level": row.to_level,
        "reason": row.reason,
        "changed_at": _iso(row.changed_at),
    }


def level_logs(assignment_id: str) -> list[dict]:
    aid = str(assignment_id or "").strip()
    try:
        rows = (
            db.session.query(TutorLevelLog)
            .filter(TutorLevelLog.assignment_id == aid)
            .order_by(TutorLevelLog.changed_at.desc(), TutorLevelLog.id.desc())
            .all()
        )
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorGuideError("TUTOR_GUIDE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return [
        {
            "from_level": r.from_level,
            "to_level": r.to_level,
            "reason": r.reason,
            "changed_at": _iso(r.changed_at),
        }
        for r in rows
    ]


def record_weakpoint(
    assignment_id: str,
    topic: str,
    severity=0.6,
    ref: str = "",
    source: str = "homework",
) -> dict:
    text = str(topic or "").strip()[:300]
    if not text:
        raise TutorGuideError("TUTOR_GUIDE_WEAKPOINT_FAILED", "弱项 topic 不能为空")
    try:
        sev = float(severity)
    except (TypeError, ValueError):
        sev = 0.6
    sev = max(0.0, min(1.0, sev))
    src = str(source or "homework").strip()
    if src not in ("homework", "review"):
        src = "homework"
    aid = str(assignment_id or "").strip()
    now = utcnow()
    try:
        row = (
            db.session.query(TutorWeakpoint)
            .filter(TutorWeakpoint.assignment_id == aid, TutorWeakpoint.topic == text)
            .one_or_none()
        )
        if row is None:
            row = TutorWeakpoint(
                id=new_id(),
                assignment_id=aid,
                topic=text,
                severity=sev,
                source=src,
                ref=str(ref or "")[:160],
                updated_at=now,
            )
            db.session.add(row)
        else:
            row.severity = sev
            row.source = src
            row.ref = str(ref or "")[:160]
            row.updated_at = now
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorGuideError("TUTOR_GUIDE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return {
        "id": row.id,
        "topic": row.topic,
        "severity": row.severity,
        "source": row.source,
        "ref": row.ref,
        "updated_at": _iso(row.updated_at),
    }


def list_weakpoints(since=None) -> list[dict]:
    since_dt = parse_since(since) if since is not None else None
    try:
        rows = (
            db.session.query(TutorWeakpoint)
            .order_by(TutorWeakpoint.severity.desc(), TutorWeakpoint.updated_at.desc())
            .all()
        )
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorGuideError("TUTOR_GUIDE_WEAKPOINT_FAILED", f"{type(exc).__name__}: {exc}") from exc
    items = []
    for row in rows:
        if since_dt is not None and row.updated_at is not None and row.updated_at < since_dt:
            continue
        items.append(
            {
                "topic": row.topic,
                "severity": float(row.severity or 0.0),
                "source": row.source or "homework",
                "ref": row.ref or "",
                "updated_at": _iso(row.updated_at) or "",
            }
        )
    return items
