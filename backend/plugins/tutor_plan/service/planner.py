"""步骤规划：拆步骤、调用 kb_search 关联知识点、覆盖自检。

跨插件只通过 resolve_tool 调用（tutor_parse_get_assignment、kb_search），
不直接访问其他插件的表或内部模块。
"""

from core.host import get_setting, resolve_tool

from . import store
from .errors import TutorPlanError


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
    """把 kb_search 的 hits 规整为契约 knowledge_points（{item_id, provenance, score}）。"""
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
        points.append({"item_id": item_id, "provenance": provenance, "score": score})
    points.sort(key=lambda p: p["score"], reverse=True)
    return points


def _load_assignment(assignment_id: str) -> dict:
    aid = str(assignment_id or "").strip()
    if not aid:
        raise TutorPlanError("TUTOR_PLAN_ASSIGNMENT_NOT_FOUND", "assignment_id 不能为空")
    tool = resolve_tool("tutor_parse_get_assignment")
    if tool is None:
        raise TutorPlanError("TUTOR_PLAN_ASSIGNMENT_NOT_FOUND", "作业解析插件未启用")
    try:
        result = tool.run(ctx=None, assignment_id=aid)
    except Exception as exc:  # noqa: BLE001
        raise TutorPlanError(
            "TUTOR_PLAN_ASSIGNMENT_NOT_FOUND", f"读取作业失败：{type(exc).__name__}: {exc}"
        ) from exc
    if result is None or not result.ok:
        code = getattr(result, "error_code", "") if result is not None else ""
        msg = getattr(result, "error", "") if result is not None else ""
        if code == "TUTOR_PARSE_ASSIGNMENT_NOT_FOUND":
            raise TutorPlanError("TUTOR_PLAN_ASSIGNMENT_NOT_FOUND", msg or f"作业 {aid} 不存在")
        raise TutorPlanError("TUTOR_PLAN_ASSIGNMENT_NOT_FOUND", f"{code}: {msg}".strip(": "))
    return result.data or {}


def _search_points(query: str) -> list[dict]:
    tool = resolve_tool("kb_search")
    if tool is None:
        raise TutorPlanError("TUTOR_PLAN_KB_UNAVAILABLE", "kb_search 未注册（kb.search 未启用）")
    try:
        result = tool.run(ctx=None, query=query)
    except Exception as exc:  # noqa: BLE001
        raise TutorPlanError(
            "TUTOR_PLAN_KB_UNAVAILABLE", f"{type(exc).__name__}: {exc}"
        ) from exc
    if result is None or not result.ok:
        code = getattr(result, "error_code", "") if result is not None else ""
        msg = getattr(result, "error", "") if result is not None else ""
        raise TutorPlanError("TUTOR_PLAN_KB_UNAVAILABLE", f"{code}: {msg}".strip(": "))
    data = result.data or {}
    hits = data.get("hits") if isinstance(data, dict) else []
    return normalize_hits(hits)


def plan_steps(assignment_id: str) -> dict:
    assignment = _load_assignment(assignment_id)
    aid = str(assignment.get("id") or assignment_id or "").strip()
    try:
        max_steps = int(get_setting("tutor.max_steps", 10) or 10)
    except (TypeError, ValueError):
        max_steps = 10
    actions = select_actions(assignment, max_steps)

    steps: list[dict] = []
    for seq, action in enumerate(actions, start=1):
        points = _search_points(action)
        steps.append(
            {
                "seq": seq,
                "action": action,
                "deliverable": f"完成「{_short(action, 60)}」的书面结果",
                "status": "pending",
                "knowledge_points": points,
                "covered": bool(points),
            }
        )

    store.replace_steps(aid, steps)
    public_steps = [
        {
            "seq": s["seq"],
            "action": s["action"],
            "deliverable": s["deliverable"],
            "knowledge_points": s["knowledge_points"],
            "covered": s["covered"],
        }
        for s in steps
    ]
    missing = [s["seq"] for s in steps if not s["covered"]]
    return {
        "steps": public_steps,
        "coverage": {
            "covered": len(steps) - len(missing),
            "total": len(steps),
            "missing": missing,
        },
    }
