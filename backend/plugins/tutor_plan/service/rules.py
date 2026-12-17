"""tutor.plan 纯规则函数（不依赖数据库/插件模型，便于单元测试复用）。"""

import hashlib

MAX_PROVENANCE_LENGTH = 512


def _short(text, limit: int = 64) -> str:
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)] + "…"


def select_actions(assignment: dict, max_steps: int) -> list[str]:
    """从作业解析结果中选出要拆解的条目（确定性规则，不补步骤）。"""
    parsed = (assignment or {}).get("parsed") or {}
    items = [str(x).strip() for x in (parsed.get("items") or []) if str(x).strip()]
    if not items:
        constraints = [str(x).strip() for x in (parsed.get("constraints") or []) if str(x).strip()]
        items = constraints
    if not items:
        title = str((assignment or {}).get("title") or "").strip()
        items = [title or "完成作业要求"]
    try:
        limit = int(max_steps)
    except (TypeError, ValueError):
        limit = 10
    limit = max(1, min(50, limit))
    return items[:limit]


def normalize_hits(hits) -> list[dict]:
    """把 kb_search 的 hits 规整为契约 knowledge_points。

    原有字段 {item_id, provenance, score} 保持不变；W1 返回的来源字段
    （source_type / source_ref）作为可选字段保留，用于界面来源标注。
    """
    points: list[dict] = []
    for hit in hits or []:
        if not isinstance(hit, dict):
            continue
        item_id = str(hit.get("item_id") or "").strip()
        provenance = str(hit.get("provenance") or "").strip()
        if not item_id or not provenance:
            continue
        try:
            score = float(hit.get("score", 0.0) or 0.0)
        except (TypeError, ValueError):
            score = 0.0
        point = {"item_id": item_id, "provenance": provenance, "score": score}
        source_type = str(hit.get("source_type") or "").strip()
        source_ref = str(hit.get("source_ref") or "").strip()
        if source_type:
            point["source_type"] = source_type
        if source_ref:
            point["source_ref"] = source_ref
        points.append(point)
    points.sort(key=lambda p: p["score"], reverse=True)
    return points


def web_provenance(url: str) -> tuple[str, str]:
    """W1 联网来源约定：material_ref = web-<URL SHA-256 前16位>；provenance = <ref>#url=<URL>。"""
    text = str(url or "").strip()
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    material_ref = f"web-{digest}"
    return material_ref, f"{material_ref}#url={text}"


def normalize_web_results(results, limit: int) -> list[dict]:
    """规整 web_search 结果：只保留 http(s)、按 URL 去重、取前 limit 条。"""
    out: list[dict] = []
    seen: set = set()
    try:
        cap = max(1, min(10, int(limit)))
    except (TypeError, ValueError):
        cap = 3
    for item in results or []:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not (url.startswith("http://") or url.startswith("https://")):
            continue
        if url in seen:
            continue
        seen.add(url)
        title = str(item.get("title") or "").strip() or url
        snippet = str(item.get("snippet") or "").strip()
        summary = str(item.get("summary") or "").strip()
        out.append(
            {
                "title": title,
                "url": url,
                "snippet": snippet,
                "summary": summary,
                "published_at": str(item.get("published_at") or item.get("date") or "").strip(),
            }
        )
        if len(out) >= cap:
            break
    return out
