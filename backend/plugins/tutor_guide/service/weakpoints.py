"""弱项汇总（只读，面向 W5）：草稿检查问题 + 未覆盖知识点。"""

from datetime import datetime

from core.host import resolve_tool

from . import store
from .errors import TutorGuideError


def _short(text, limit: int = 120) -> str:
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)] + "…"


def expose_weakpoints(since=None) -> dict:
    try:
        since_dt = store.parse_since(since) if since not in (None, "") else None
        stored = store.list_weakpoints(since=since)
        tool = resolve_tool("tutor_plan_uncovered_steps")
        if tool is None:
            raise TutorGuideError("TUTOR_GUIDE_WEAKPOINT_FAILED", "步骤规划插件未启用")
        try:
            result = tool.run(ctx=None)
        except Exception as exc:  # noqa: BLE001
            raise TutorGuideError(
                "TUTOR_GUIDE_WEAKPOINT_FAILED", f"{type(exc).__name__}: {exc}"
            ) from exc
        if result is None or not result.ok:
            code = getattr(result, "error_code", "") if result is not None else ""
            msg = getattr(result, "error", "") if result is not None else ""
            raise TutorGuideError(
                "TUTOR_GUIDE_WEAKPOINT_FAILED", f"读取未覆盖步骤失败：{code}: {msg}".strip(": ")
            )
        data = result.data or {}
        steps = data.get("steps") if isinstance(data, dict) else []
    except TutorGuideError as exc:
        if exc.code == "TUTOR_GUIDE_WEAKPOINT_FAILED":
            raise
        raise TutorGuideError("TUTOR_GUIDE_WEAKPOINT_FAILED", exc.detail) from exc

    merged: dict = {}
    for item in stored or []:
        if not isinstance(item, dict):
            continue
        topic = str(item.get("topic") or "").strip()
        if not topic:
            continue
        key = (topic, str(item.get("source") or "homework"), str(item.get("ref") or ""))
        merged[key] = {
            "topic": topic,
            "severity": float(item.get("severity") or 0.0),
            "source": str(item.get("source") or "homework"),
            "ref": str(item.get("ref") or ""),
            "updated_at": str(item.get("updated_at") or ""),
        }

    for step in steps or []:
        if not isinstance(step, dict):
            continue
        topic = _short(step.get("action") or "", 120)
        if not topic:
            continue
        updated_at = str(step.get("updated_at") or step.get("created_at") or "")
        if since_dt is not None and updated_at:
            try:
                ts = datetime.fromisoformat(updated_at)
            except ValueError:
                ts = None
            if ts is not None and ts < since_dt:
                continue
        item = {
            "topic": topic,
            "severity": 0.6,
            "source": "homework",
            "ref": f"{step.get('assignment_id', '')}#step={step.get('seq', '')}",
            "updated_at": updated_at,
        }
        key = (item["topic"], item["source"], item["ref"])
        existing = merged.get(key)
        if existing is None or float(existing.get("severity") or 0.0) < item["severity"]:
            merged[key] = item

    items = list(merged.values())
    items.sort(
        key=lambda w: (float(w.get("severity") or 0.0), str(w.get("updated_at") or "")),
        reverse=True,
    )
    return {"weakpoints": items}
