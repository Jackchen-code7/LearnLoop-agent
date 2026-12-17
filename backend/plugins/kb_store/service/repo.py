"""知识库仓储：幂等写入、分页查询、向量读写与统计。

本层只依赖 Host API（db / new_id / utcnow）与 SQLAlchemy；错误统一抛
`StoreError(code, detail)`，由 tools 层包装为 `ToolResult.failure`。

向量存储格式：float32 小端字节串（`struct` 打包），与 kb.embed 的
numpy `<f4` 字节序一致；`load_index` 以 base64 交给 kb.search 解码。
"""

import base64

from core.host import db, new_id, utcnow
from sqlalchemy import func

from ..models import KbEmbedding, KbItem
from .codec import pack_vector, unpack_vector  # noqa: F401  (unpack_vector 供外部复用)


class StoreError(Exception):
    """仓储层错误：携带已登记的错误码与可读细节。"""

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(detail or code)


def _iso(dt):
    return dt.isoformat(timespec="seconds") if dt else None


def serialize_item(row: KbItem) -> dict:
    return {
        "id": row.id,
        "text": row.text,
        "provenance": row.provenance,
        "source_ref": row.source_ref,
        "source_type": row.source_type,
        "created_at": _iso(row.created_at),
    }


def _existing_provenances(provs: list) -> set:
    """分批查询已存在的 provenance（避免 SQLite 变量数上限）。"""
    existing: set = set()
    unique = list(dict.fromkeys(provs))
    for start in range(0, len(unique), 500):
        batch = unique[start:start + 500]
        rows = db.session.query(KbItem.provenance).filter(KbItem.provenance.in_(batch)).all()
        existing.update(p for (p,) in rows)
    return existing


def filter_new(provenances) -> dict:
    """返回本次提交中已存在与尚不存在的 provenance（保持输入顺序）。"""
    provs = [str(p).strip() for p in (provenances or []) if str(p).strip()]
    ordered = list(dict.fromkeys(provs))
    try:
        existing = _existing_provenances(ordered)
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return {
        "existing": [p for p in ordered if p in existing],
        "new": [p for p in ordered if p not in existing],
    }


def write_items(entries) -> dict:
    """在单个事务里写入条目及其向量；同一 provenance 已存在则跳过。

    entries 每项：{text, provenance, source_ref?, source_type?, vector, model?}
    返回：{item_ids, indexed, skipped}
    """
    if not isinstance(entries, list):
        raise StoreError("KB_STORE_DB_FAILED", "entries 必须是数组")
    cleaned: list = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise StoreError("KB_STORE_DB_FAILED", "entry 必须是对象")
        provenance = str(entry.get("provenance") or "").strip()
        text = str(entry.get("text") or "").strip()
        if not provenance or not text:
            raise StoreError("KB_STORE_DB_FAILED", "entry 缺少 provenance 或 text")
        vector = entry.get("vector")
        if not isinstance(vector, (list, tuple)) or not vector:
            raise StoreError("KB_STORE_DB_FAILED", "entry 缺少 vector")
        source_ref = str(entry.get("source_ref") or provenance.split("#", 1)[0]).strip()
        source_type = str(entry.get("source_type") or "other").strip() or "other"
        cleaned.append({
            "provenance": provenance,
            "text": text,
            "source_ref": source_ref,
            "source_type": source_type,
            "vector": [float(v) for v in vector],
            "model": str(entry.get("model") or ""),
        })

    if not cleaned:
        return {"item_ids": [], "indexed": 0, "skipped": 0}

    # 批内去重：同一 provenance 只保留第一条，其余计入 skipped
    unique: list = []
    seen: set = set()
    skipped = 0
    for row in cleaned:
        if row["provenance"] in seen:
            skipped += 1
            continue
        seen.add(row["provenance"])
        unique.append(row)

    try:
        existing = _existing_provenances([r["provenance"] for r in unique])
        item_ids: list = []
        pending: list = []
        now = utcnow()
        for row in unique:
            if row["provenance"] in existing:
                skipped += 1
                continue
            item = KbItem(
                id=new_id(),
                text=row["text"],
                provenance=row["provenance"],
                source_ref=row["source_ref"],
                source_type=row["source_type"],
                created_at=now,
            )
            db.session.add(item)
            pending.append((item, row))
        # 两张表只有外键列、没有 relationship()，SQLAlchemy 的 unit-of-work
        # 不会根据外键推断 INSERT 顺序，可能先发 embedding 的 INSERT；
        # 在 PRAGMA foreign_keys=ON 的连接上（任务 worker 线程的新连接）
        # 这会触发外键失败。显式 flush 固定顺序：先条目，后向量。
        db.session.flush()
        for item, row in pending:
            db.session.add(KbEmbedding(
                id=new_id(),
                item_id=item.id,
                vector=pack_vector(row["vector"]),
                dim=len(row["vector"]),
                model=row["model"],
                created_at=now,
            ))
            item_ids.append(item.id)
        db.session.commit()
        return {"item_ids": item_ids, "indexed": len(item_ids), "skipped": skipped}
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc


def list_items(source_ref=None, source_type=None, limit: int = 20, offset: int = 0) -> dict:
    """分页列出条目，可按 source_ref / source_type 过滤。"""
    try:
        query = db.session.query(KbItem)
        if source_ref:
            query = query.filter(KbItem.source_ref == str(source_ref))
        if source_type:
            query = query.filter(KbItem.source_type == str(source_type))
        total = query.count()
        rows = (
            query.order_by(KbItem.created_at.desc(), KbItem.id.desc())
            .offset(int(offset))
            .limit(int(limit))
            .all()
        )
        return {
            "items": [serialize_item(row) for row in rows],
            "total": int(total),
            "limit": int(limit),
            "offset": int(offset),
        }
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc


def get_item(item_id) -> dict:
    """取单条详情；不存在时返回 KB_STORE_NOT_FOUND。"""
    key = str(item_id or "").strip()
    try:
        row = db.session.get(KbItem, key) if key else None
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
    if row is None:
        raise StoreError("KB_STORE_NOT_FOUND", f"条目 {item_id} 不存在")
    return serialize_item(row)


def all_items() -> dict:
    """全部条目（不含向量），供 kb.embed 重建索引使用。"""
    try:
        rows = (
            db.session.query(KbItem)
            .order_by(KbItem.created_at.asc(), KbItem.id.asc())
            .all()
        )
        return {
            "items": [
                {
                    "id": r.id,
                    "text": r.text,
                    "provenance": r.provenance,
                    "source_ref": r.source_ref,
                    "source_type": r.source_type,
                }
                for r in rows
            ]
        }
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc


def vector_meta() -> dict:
    """向量表的元信息（不含向量本体），供 kb.embed 增量重建判断。"""
    try:
        rows = (
            db.session.query(
                KbEmbedding.item_id, KbEmbedding.dim, KbEmbedding.model, KbEmbedding.created_at
            )
            .all()
        )
        return {
            "vectors": [
                {
                    "item_id": item_id,
                    "dim": int(dim or 0),
                    "model": model or "",
                    "created_at": _iso(created_at),
                }
                for item_id, dim, model, created_at in rows
            ]
        }
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc


def load_index() -> dict:
    """取全部"条目 + 向量"，供 kb.search 构建内存索引。

    返回 items 中每条带 `vector_b64`（float32 小端字节的 base64）与 `dim`。
    """
    try:
        rows = (
            db.session.query(KbEmbedding, KbItem)
            .join(KbItem, KbEmbedding.item_id == KbItem.id)
            .order_by(KbItem.created_at.asc(), KbItem.id.asc())
            .all()
        )
        dim = 0
        items: list = []
        for emb, item in rows:
            emb_dim = int(emb.dim or 0)
            if dim == 0:
                dim = emb_dim
            items.append({
                "item_id": item.id,
                "text": item.text,
                "provenance": item.provenance,
                "source_ref": item.source_ref,
                "source_type": item.source_type,
                "vector_b64": base64.b64encode(emb.vector or b"").decode("ascii"),
                "dim": emb_dim,
                "model": emb.model or "",
            })
        return {"dim": dim, "items": items}
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc


def upsert_embeddings(embeddings) -> dict:
    """写入/覆盖向量（按 item_id 唯一）。返回 {indexed}。"""
    if not isinstance(embeddings, list):
        raise StoreError("KB_STORE_DB_FAILED", "embeddings 必须是数组")
    if not embeddings:
        return {"indexed": 0}
    try:
        now = utcnow()
        indexed = 0
        for spec in embeddings:
            if not isinstance(spec, dict):
                raise StoreError("KB_STORE_DB_FAILED", "embedding 必须是对象")
            item_id = str(spec.get("item_id") or "").strip()
            vector = spec.get("vector")
            if not item_id or not isinstance(vector, (list, tuple)) or not vector:
                raise StoreError("KB_STORE_DB_FAILED", "embedding 缺少 item_id 或 vector")
            item = db.session.get(KbItem, item_id)
            if item is None:
                raise StoreError("KB_STORE_NOT_FOUND", f"条目 {item_id} 不存在")
            blob = pack_vector(vector)
            dim = len(vector)
            model = str(spec.get("model") or "")
            row = (
                db.session.query(KbEmbedding)
                .filter(KbEmbedding.item_id == item_id)
                .one_or_none()
            )
            if row is None:
                db.session.add(KbEmbedding(
                    id=new_id(), item_id=item_id, vector=blob, dim=dim,
                    model=model, created_at=now,
                ))
            else:
                row.vector = blob
                row.dim = dim
                row.model = model
                row.created_at = now
            indexed += 1
        db.session.commit()
        return {"indexed": indexed}
    except StoreError:
        db.session.rollback()
        raise
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc


def lookup_items(provenances=None, source_ref=None) -> dict:
    """按 provenance 列表或 source_ref 查询已有条目的标识信息（只读）。

    返回 {"items": [{item_id, provenance, source_ref, source_type}]}：
    - 传 provenances 时按输入顺序返回已命中的条目（未命中的不返回）；
    - 只传 source_ref 时按 created_at 升序，最多 500 条；
    - 两者同时传时取交集；
    - 空结果返回 {"items": []}（不是错误）。
    """
    try:
        query = db.session.query(KbItem)
        if provenances is not None:
            provs = [str(p).strip() for p in provenances if str(p).strip()]
            if not provs:
                return {"items": []}
            query = query.filter(KbItem.provenance.in_(provs))
        if source_ref:
            query = query.filter(KbItem.source_ref == str(source_ref))
        rows = (
            query.order_by(KbItem.created_at.asc(), KbItem.id.asc())
            .limit(500)
            .all()
        )
        items = [
            {
                "item_id": row.id,
                "provenance": row.provenance,
                "source_ref": row.source_ref,
                "source_type": row.source_type,
            }
            for row in rows
        ]
        if provenances is not None:
            order: dict = {}
            for value in provenances:
                key = str(value).strip()
                if key and key not in order:
                    order[key] = len(order)
            items.sort(key=lambda it: order.get(it["provenance"], 10 ** 9))
        return {"items": items}
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc


def stats() -> dict:
    """条目数、向量数、当前维度、最近索引时间。"""
    try:
        items = db.session.query(func.count(KbItem.id)).scalar() or 0
        embeddings = db.session.query(func.count(KbEmbedding.id)).scalar() or 0
        last = db.session.query(func.max(KbEmbedding.created_at)).scalar()
        newest = (
            db.session.query(KbEmbedding.dim)
            .order_by(KbEmbedding.created_at.desc(), KbEmbedding.id.desc())
            .limit(1)
            .scalar()
        )
        return {
            "items": int(items),
            "embeddings": int(embeddings),
            "dim": int(newest or 0),
            "last_indexed_at": _iso(last),
        }
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        raise StoreError("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}") from exc
