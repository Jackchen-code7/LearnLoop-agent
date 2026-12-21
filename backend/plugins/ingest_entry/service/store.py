"""资料写入仅涉及 ingest 两张表，知识库由任务调用 W1 维护。"""

from pathlib import Path

from core.host import DomainError, db, file_path, get_task

from ..models import Chunk, Material


def add_material(file_id, name, size):
    row = Material(
        id=file_id, file_id=file_id, title=name,
        form=Path(name).suffix[1:].lower(), size=size, state="queued",
    )
    db.session.add(row)
    return row


def begin(file_id, task_id):
    if not isinstance(file_id, str) or not file_id:
        raise DomainError("INGEST_FILE_MISSING")
    row = db.session.get(Material, file_id)
    if row is None:
        # 任务台也可以传入由平台文件接口生成的 file_id。
        stored = file_path(file_id)
        if not stored:
            raise DomainError("INGEST_FILE_MISSING")
        path = Path(stored)
        row = add_material(file_id, path.name, path.stat().st_size)
    if row.state != "indexed":
        row.task_id = task_id
        row.state = "processing"
        row.error_code = None
        row.reason = None
        db.session.commit()
    return row


def save_chunks(row, chunks, locations):
    # 整批保存后再写 W1。重试直接使用已存块，避免配置变化造成出处漂移。
    for seq, (chunk, location) in enumerate(zip(chunks, locations, strict=True), 1):
        db.session.add(Chunk(
            material_id=row.id, seq=seq, text=chunk["text"],
            provenance=chunk["provenance"], location=location,
        ))
    row.chunk_count = len(chunks)
    db.session.commit()


def chunks_after(material_id, cursor=0, limit=None):
    query = db.session.query(Chunk).filter(
        Chunk.material_id == material_id, Chunk.seq > cursor,
    ).order_by(Chunk.seq)
    if limit is not None:
        query = query.limit(limit)
    return query.all()


def status(row):
    """同步平台主动中止、预算耗尽和意外终止等决策器无法收到的状态。"""
    if row.state in ("queued", "processing") and row.task_id:
        task = get_task(row.task_id)
        if task and task["state"] in ("ABORTED", "FAILED", "PARTIAL"):
            reason = (task["result"] or {}).get("summary") or "任务已中止，可重新入库"
            return "failed", task["error_code"] or task["state"], reason
    return row.state, row.error_code, row.reason


def describe(row, *, detail=False):
    state, code, reason = status(row)
    data = {
        "id": row.id, "file_id": row.file_id, "task_id": row.task_id,
        "title": row.title, "form": row.form, "size": row.size,
        "state": state, "error_code": code, "reason": reason,
        "chunk_count": row.chunk_count, "indexed_count": row.indexed_count,
        "created_at": row.created_at.isoformat(timespec="seconds"),
    }
    if detail:
        data["warnings"] = row.warnings
        data["chunks"] = [
            {"seq": chunk.seq, "text": chunk.text, "provenance": chunk.provenance,
             "location": chunk.location}
            for chunk in chunks_after(row.id)
        ]
    return data
