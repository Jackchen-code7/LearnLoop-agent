"""语义检索：查询编码 → 从向量表加载全部向量 → 余弦相似度排序与阈值过滤。

不维护持久索引文件：每次检索都从 `plg_kb_store_embedding` 读取向量
（经 kb.store 的内部工具 `kb_store_load_index`），因此进程重启后自动
从表中重建索引。向量存储与编码输出都已完成 L2 归一化，余弦相似度
等于点积。
"""

import base64
import struct

from core.host import get_setting, resolve_tool

DEFAULT_TOP_K = 5
DEFAULT_MIN_SCORE = 0.45


class SearchError(Exception):
    """检索层错误：携带错误码与可读细节。"""

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(detail or code)


def _internal_tool(name: str):
    tool = resolve_tool(name)
    if tool is None:
        raise SearchError(
            "KB_SEARCH_INDEX_EMPTY",
            f"内部工具 {name} 未注册（依赖插件未启用）",
        )
    return tool


def _resolve_top_k(top_k) -> int:
    if top_k is None:
        try:
            top_k = int(get_setting("kb.top_k", DEFAULT_TOP_K))
        except (TypeError, ValueError):
            top_k = DEFAULT_TOP_K
    try:
        value = int(top_k)
    except (TypeError, ValueError):
        value = DEFAULT_TOP_K
    return max(1, min(50, value))


def _resolve_min_score() -> float:
    try:
        value = float(get_setting("kb.min_score", DEFAULT_MIN_SCORE))
    except (TypeError, ValueError):
        value = DEFAULT_MIN_SCORE
    return value


def cosine_scores(query_vector: list, entries: list) -> list:
    """纯函数：计算查询向量与每条向量（dict 含 vector）的点积。

    入参 entries：list[{"item_id", "text", ..., "vector": tuple/list[float]}]。
    维度不一致的条目会被跳过（例如更换模型后尚未重建的旧向量）。
    返回 [(entry, score)]，未排序。
    """
    dim = len(query_vector)
    scored: list = []
    for entry in entries:
        vector = entry.get("vector") or ()
        if len(vector) != dim:
            continue
        score = sum(float(a) * float(b) for a, b in zip(query_vector, vector))
        scored.append((entry, score))
    return scored


def rank_hits(scored: list, top_k: int, min_score: float) -> list:
    """纯函数：过滤低于阈值的命中，按分数降序取前 top_k 条。"""
    filtered = [(entry, score) for entry, score in scored if score >= min_score]
    filtered.sort(key=lambda pair: (-pair[1], str(pair[0].get("item_id") or "")))
    return filtered[: max(0, int(top_k))]


def _decode_vectors(items: list) -> list:
    entries: list = []
    for item in items:
        blob = base64.b64decode(item.get("vector_b64") or "")
        count = len(blob) // 4
        if count == 0 or count != int(item.get("dim") or 0):
            continue
        entries.append({
            "item_id": item.get("item_id"),
            "text": item.get("text"),
            "provenance": item.get("provenance"),
            "source_ref": item.get("source_ref"),
            "source_type": item.get("source_type"),
            "vector": struct.unpack(f"<{count}f", blob),
        })
    return entries


def search(query, top_k=None) -> dict:
    """kb_search 的业务实现。返回 {"hits": [...]}。"""
    query = str(query or "").strip()
    if not query:
        raise SearchError("KB_SEARCH_EMPTY_QUERY", "检索问题不能为空")

    limit = _resolve_top_k(top_k)
    min_score = _resolve_min_score()

    # 1) 先编码查询：向量模型未配置/加载失败时给出明确的 capability 错误
    embed_tool = resolve_tool("kb_embed_text")
    if embed_tool is None:
        raise SearchError(
            "KB_SEARCH_EMBED_FAILED",
            "内部工具 kb_embed_text 未注册（kb.embed 未启用）",
        )
    embedded = embed_tool.run(ctx=None, text=query, is_query=True)
    if not embedded.ok:
        raise SearchError(
            "KB_SEARCH_EMBED_FAILED",
            f"查询向量编码失败：{embedded.error_code} {embedded.error}",
        )
    vector = list((embedded.data or {}).get("vector") or [])
    if not vector:
        raise SearchError("KB_SEARCH_EMBED_FAILED", "查询向量为空")

    # 2) 从向量表加载索引（不持久化索引文件，重启后自动从表重建）
    index_tool = _internal_tool("kb_store_load_index")
    loaded = index_tool.run(ctx=None)
    if not loaded.ok:
        raise SearchError(
            "KB_SEARCH_INDEX_EMPTY",
            f"索引不可用：{loaded.error_code} {loaded.error}",
        )
    items = (loaded.data or {}).get("items") or []
    if not items:
        raise SearchError("KB_SEARCH_INDEX_EMPTY", "知识库索引为空，请先写入内容或执行 kb_reindex")

    entries = _decode_vectors(items)
    if not entries:
        raise SearchError("KB_SEARCH_INDEX_EMPTY", "索引中的向量格式无效，请执行 kb_reindex 重建")

    scored = cosine_scores(vector, entries)
    if not scored:
        raise SearchError(
            "KB_SEARCH_INDEX_EMPTY",
            "现有向量维度与当前模型不一致，请执行 kb_reindex 重建索引",
        )

    hits: list = []
    for entry, score in rank_hits(scored, limit, min_score):
        hits.append({
            "item_id": entry["item_id"],
            "text": entry["text"],
            "provenance": entry["provenance"],
            "score": round(float(score), 6),
            "source_ref": entry["source_ref"],
            "source_type": entry["source_type"],
        })
    return {"hits": hits}
