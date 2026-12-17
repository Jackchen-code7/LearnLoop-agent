"""步骤与联网来源记录持久化（仅 tutor.plan 使用）。"""

import json

from core.host import db, new_id, utcnow

from ..models import TutorStep, TutorWebSource
from .errors import TutorPlanError


def _iso(dt):
    return dt.isoformat(timespec="seconds") if dt else None


def _decode_kps(raw):
    try:
        data = json.loads(raw or "[]")
    except (json.JSONDecodeError, TypeError):
        data = []
    return data if isinstance(data, list) else []


def serialize_step(row: TutorStep) -> dict:
    return {
        "id": row.id,
        "assignment_id": row.assignment_id,
        "seq": int(row.seq or 0),
        "action": row.action or "",
        "deliverable": row.deliverable or "",
        "status": row.status or "pending",
        "knowledge_points": _decode_kps(row.knowledge_points),
        "covered": bool(row.covered),
        "web_sources": [],
        "created_at": _iso(row.created_at),
        "updated_at": _iso(row.updated_at),
    }


def serialize_web_source(row: TutorWebSource) -> dict:
    return {
        "title": row.title or "",
        "url": row.url or "",
        "snippet": row.snippet or "",
        "summary": row.summary or "",
        "published_at": row.published_at or "",
        "provenance": row.provenance or "",
        "kb_item_id": row.kb_item_id or "",
        "status": row.status or "reference",
        "error": row.error or "",
    }


def _web_sources_by_step(assignment_id: str) -> dict:
    rows = (
        db.session.query(TutorWebSource)
        .filter(TutorWebSource.assignment_id == assignment_id)
        .order_by(TutorWebSource.step_seq.asc(), TutorWebSource.rank.asc())
        .all()
    )
    grouped: dict = {}
    for row in rows:
        grouped.setdefault(int(row.step_seq or 0), []).append(serialize_web_source(row))
    return grouped


def replace_steps(assignment_id: str, steps: list[dict]) -> None:
    """覆盖写入某作业的步骤（同一 assignment 以最新规划为准）。"""
    aid = str(assignment_id or "").strip()
    now = utcnow()
    try:
        db.session.query(TutorStep).filter(TutorStep.assignment_id == aid).delete(
            synchronize_session=False
        )
        db.session.flush()
        rows = []
        for step in steps or []:
            rows.append(
                TutorStep(
                    id=new_id(),
                    assignment_id=aid,
                    seq=int(step.get("seq") or 0),
                    action=str(step.get("action") or ""),
                    deliverable=str(step.get("deliverable") or ""),
                    status=str(step.get("status") or "pending"),
                    knowledge_points=json.dumps(
                        step.get("knowledge_points") or [], ensure_ascii=False
                    ),
                    covered=bool(step.get("covered")),
                    created_at=now,
                    updated_at=now,
                )
            )
        db.session.add_all(rows)
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorPlanError("TUTOR_PLAN_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc


def replace_web_sources(assignment_id: str, sources: list[dict]) -> None:
    """覆盖写入某作业的联网来源记录（重复规划以最新结果为准）。"""
    aid = str(assignment_id or "").strip()
    now = utcnow()
    try:
        db.session.query(TutorWebSource).filter(TutorWebSource.assignment_id == aid).delete(
            synchronize_session=False
        )
        db.session.flush()
        rows = []
        for src in sources or []:
            rows.append(
                TutorWebSource(
                    id=new_id(),
                    assignment_id=aid,
                    step_seq=int(src.get("step_seq") or 0),
                    rank=int(src.get("rank") or 0),
                    query=str(src.get("query") or ""),
                    url=str(src.get("url") or "")[:1024],
                    title=str(src.get("title") or "")[:500],
                    snippet=str(src.get("snippet") or ""),
                    summary=str(src.get("summary") or ""),
                    published_at=str(src.get("published_at") or "")[:64],
                    material_ref=str(src.get("material_ref") or "")[:80],
                    provenance=str(src.get("provenance") or "")[:512],
                    kb_item_id=str(src.get("kb_item_id") or ""),
                    status=str(src.get("status") or "reference")[:24],
                    error=str(src.get("error") or ""),
                    created_at=now,
                    updated_at=now,
                )
            )
        db.session.add_all(rows)
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorPlanError("TUTOR_PLAN_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc


def list_steps(assignment_id: str) -> list[dict]:
    aid = str(assignment_id or "").strip()
    try:
        rows = (
            db.session.query(TutorStep)
            .filter(TutorStep.assignment_id == aid)
            .order_by(TutorStep.seq.asc())
            .all()
        )
        web_map = _web_sources_by_step(aid)
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorPlanError("TUTOR_PLAN_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    steps = []
    for row in rows:
        item = serialize_step(row)
        item["web_sources"] = web_map.get(item["seq"], [])
        steps.append(item)
    return steps


def get_step(assignment_id: str, seq) -> dict:
    aid = str(assignment_id or "").strip()
    try:
        seq_int = int(seq)
    except (TypeError, ValueError):
        raise TutorPlanError("TUTOR_PLAN_STEP_NOT_FOUND", f"步骤序号非法：{seq}")
    try:
        row = (
            db.session.query(TutorStep)
            .filter(TutorStep.assignment_id == aid, TutorStep.seq == seq_int)
            .one_or_none()
        )
        web_map = _web_sources_by_step(aid)
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorPlanError("TUTOR_PLAN_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    if row is None:
        raise TutorPlanError("TUTOR_PLAN_STEP_NOT_FOUND", f"作业 {aid} 的步骤 {seq_int} 不存在")
    item = serialize_step(row)
    item["web_sources"] = web_map.get(seq_int, [])
    return item


def list_uncovered_steps() -> list[dict]:
    try:
        rows = (
            db.session.query(TutorStep)
            .filter(TutorStep.covered.is_(False))
            .order_by(TutorStep.created_at.desc(), TutorStep.id.desc())
            .all()
        )
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise TutorPlanError("TUTOR_PLAN_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return [serialize_step(r) for r in rows]
