"""入库与重建索引的业务逻辑。

流程要点：
- 先校验全部 chunks 与 provenance，再编码，再一次性写入（store 在单事务里
  写条目+向量），任何一步失败都不会留下半截数据；
- 幂等：先向 kb.store 查重，已有 provenance 直接计入 skipped，不重复编码；
- 跨插件只通过 Host API `resolve_tool` 调用下游工具，且只在函数执行期解析。
"""

import re

from core.host import get_setting, resolve_tool

from . import encoder as enc_service

SOURCE_TYPES = ("document", "video", "other")
MAX_PROVENANCE_LENGTH = 512   # 与 plg_kb_store_item.provenance 列宽一致（契约约定）

_DOC_PROVENANCE = re.compile(r"^(?:page|para)=\d+$")
_VIDEO_PROVENANCE = re.compile(r"^t=\d+(?:\.\d+)?-\d+(?:\.\d+)?$")


class IngestError(Exception):
    """入库/重建索引错误：携带错误码与可读细节。"""

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(detail or code)


def validate_provenance(material_ref: str, source_type: str, provenance: str) -> bool:
    """校验 provenance 是否形如 `<material_ref>#<定位>` 且定位符合来源类型。"""
    if not material_ref or not provenance:
        return False
    if len(provenance) > MAX_PROVENANCE_LENGTH:
        return False
    prefix = material_ref + "#"
    if not provenance.startswith(prefix):
        return False
    frag = provenance[len(prefix):]
    if not frag:
        return False
    if source_type == "document":
        return bool(_DOC_PROVENANCE.match(frag))
    if source_type == "video":
        return bool(_VIDEO_PROVENANCE.match(frag))
    return True   # other：任意非空定位


def _internal_tool(name: str):
    tool = resolve_tool(name)
    if tool is None:
        raise IngestError(
            "KB_EMBED_FAILED",
            f"内部工具 {name} 未注册（依赖插件 kb.store 未启用）",
        )
    return tool


def _encode_error(exc: Exception) -> IngestError:
    if isinstance(exc, enc_service.EmbedError):
        return IngestError("KB_EMBED_FAILED", exc.detail)
    return IngestError("KB_EMBED_FAILED", f"{type(exc).__name__}: {exc}")


def ingest_chunks(material_ref, source_type, chunks) -> dict:
    """kb_ingest_chunks 的业务实现。返回 {indexed, item_ids, skipped}。"""
    material_ref = str(material_ref or "").strip()
    if not isinstance(chunks, list) or not chunks:
        raise IngestError("KB_EMBED_EMPTY_CHUNKS", "chunks 不得为空")

    source_type = str(source_type or "other").strip() or "other"
    if source_type not in SOURCE_TYPES:
        raise IngestError("BAD_PARAMS", "source_type 必须为 document / video / other")
    if not material_ref:
        raise IngestError("KB_EMBED_BAD_PROVENANCE", "material_ref 不得为空")

    cleaned: list = []
    for idx, chunk in enumerate(chunks):
        if not isinstance(chunk, dict):
            raise IngestError("KB_EMBED_EMPTY_CHUNKS", f"第 {idx + 1} 个 chunk 必须是对象")
        text = str(chunk.get("text") or "").strip()
        if not text:
            raise IngestError("KB_EMBED_EMPTY_CHUNKS", f"第 {idx + 1} 个 chunk 的 text 为空")
        provenance = str(chunk.get("provenance") or "").strip()
        if not validate_provenance(material_ref, source_type, provenance):
            raise IngestError(
                "KB_EMBED_BAD_PROVENANCE",
                f"第 {idx + 1} 个 chunk 的 provenance 不符合约定：{provenance or '(空)'}",
            )
        cleaned.append({"text": text, "provenance": provenance})

    # 批内去重：同一 provenance 只保留第一条（最终 skipped 统一按总数 - indexed 计算）
    deduped: list = []
    seen: set = set()
    for chunk in cleaned:
        if chunk["provenance"] in seen:
            continue
        seen.add(chunk["provenance"])
        deduped.append(chunk)

    # 查重：已存在的 provenance 跳过，不编码
    filter_tool = _internal_tool("kb_store_filter_new")
    res = filter_tool.run(ctx=None, provenances=[c["provenance"] for c in deduped])
    if not res.ok:
        raise IngestError(
            "KB_EMBED_FAILED",
            f"查询已有条目失败：{res.error_code} {res.error}",
        )
    existing = set((res.data or {}).get("existing") or [])
    todo = [c for c in deduped if c["provenance"] not in existing]
    if not todo:
        return {"indexed": 0, "item_ids": [], "skipped": len(chunks)}

    try:
        vectors, dim, label = enc_service.encode_documents([c["text"] for c in todo])
    except Exception as exc:  # noqa: BLE001
        raise _encode_error(exc) from exc

    if len(vectors) != len(todo):
        raise IngestError(
            "KB_EMBED_FAILED",
            f"编码结果数量不一致：期望 {len(todo)} 条，得到 {len(vectors)} 条",
        )

    entries = [
        {
            "text": chunk["text"],
            "provenance": chunk["provenance"],
            "source_ref": material_ref,
            "source_type": source_type,
            "vector": vector,
            "model": label,
        }
        for chunk, vector in zip(todo, vectors)
    ]

    write_tool = _internal_tool("kb_store_write_items")
    written = write_tool.run(ctx=None, entries=entries)
    if not written.ok:
        raise IngestError(
            "KB_EMBED_FAILED",
            f"写入知识库失败：{written.error_code} {written.error}",
        )
    data = written.data or {}
    indexed = int(data.get("indexed") or 0)
    return {
        "indexed": indexed,
        "item_ids": list(data.get("item_ids") or []),
        "skipped": max(0, len(chunks) - indexed),
    }


def reindex(force=False) -> dict:
    """kb_reindex 的业务实现。返回 {indexed, dim}。

    force=true：全量重新编码并覆盖向量；
    force=false：仅补齐缺失、维度不符或模型不符的向量。
    """
    force = bool(force)
    try:
        current_dim = enc_service.encoder_dim()
        current_label = enc_service.current_model_label()
    except Exception as exc:  # noqa: BLE001
        raise _encode_error(exc) from exc

    items_res = _internal_tool("kb_store_all_items").run(ctx=None)
    if not items_res.ok:
        raise IngestError(
            "KB_EMBED_FAILED",
            f"读取条目失败：{items_res.error_code} {items_res.error}",
        )
    items = (items_res.data or {}).get("items") or []
    if not items:
        return {"indexed": 0, "dim": int(current_dim or 0)}

    meta_res = _internal_tool("kb_store_vector_meta").run(ctx=None)
    if not meta_res.ok:
        raise IngestError(
            "KB_EMBED_FAILED",
            f"读取向量元信息失败：{meta_res.error_code} {meta_res.error}",
        )
    existing: dict = {}
    for meta in (meta_res.data or {}).get("vectors") or []:
        existing[str(meta.get("item_id"))] = (
            int(meta.get("dim") or 0),
            str(meta.get("model") or ""),
        )

    targets: list = []
    for item in items:
        meta = existing.get(str(item.get("id")))
        if (
            force
            or meta is None
            or meta[0] != int(current_dim or 0)
            or meta[1] != current_label
        ):
            targets.append(item)
    if not targets:
        return {"indexed": 0, "dim": int(current_dim or 0)}

    try:
        vectors, dim, label = enc_service.encode_documents([str(it.get("text") or "") for it in targets])
    except Exception as exc:  # noqa: BLE001
        raise _encode_error(exc) from exc
    if len(vectors) != len(targets):
        raise IngestError(
            "KB_EMBED_FAILED",
            f"编码结果数量不一致：期望 {len(targets)} 条，得到 {len(vectors)} 条",
        )

    embeddings = [
        {"item_id": item["id"], "vector": vector, "model": label}
        for item, vector in zip(targets, vectors)
    ]
    up_res = _internal_tool("kb_store_upsert_embeddings").run(ctx=None, embeddings=embeddings)
    if not up_res.ok:
        raise IngestError(
            "KB_EMBED_FAILED",
            f"写入向量失败：{up_res.error_code} {up_res.error}",
        )
    return {
        "indexed": int((up_res.data or {}).get("indexed") or 0),
        "dim": int(dim or 0),
    }


def embed_text(text, is_query=True) -> dict:
    """内部工具 kb_embed_text：把一段文本编码成向量（供 kb.search 编码查询）。"""
    text = str(text or "").strip()
    if not text:
        raise IngestError("KB_EMBED_FAILED", "待编码文本为空")
    try:
        if is_query:
            vector, dim, label = enc_service.encode_query(text)
        else:
            vectors, dim, label = enc_service.encode_documents([text])
            vector = vectors[0] if vectors else []
    except Exception as exc:  # noqa: BLE001
        raise _encode_error(exc) from exc
    return {"vector": vector, "dim": int(dim or 0), "model": label}


def current_top_k(default: int = 5) -> int:
    """读 kb.top_k 并夹到合法范围（供上层参考；kb.search 使用同组设置）。"""
    try:
        value = int(get_setting("kb.top_k", default))
    except (TypeError, ValueError):
        value = default
    return max(1, min(50, value))
