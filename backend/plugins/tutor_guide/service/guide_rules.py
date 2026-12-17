"""tutor.guide 纯规则函数（不依赖数据库/插件模型，便于单元测试复用）。"""

from .errors import TutorGuideError

L4_MARKER = "AI 生成，不可提交"

LEVEL_RULES = {
    "L1": {
        "allowed": ("查看步骤拆解", "查看知识点出处"),
        "forbidden": ("查看示范解答", "提交草稿检查"),
        "submittable": True,
    },
    "L2": {
        "allowed": ("查看启发式提示", "查看知识点出处"),
        "forbidden": ("查看完整解答", "提交草稿检查"),
        "submittable": True,
    },
    "L3": {
        "allowed": ("查看详细分步指导", "提交草稿检查"),
        "forbidden": ("查看完整示范解答",),
        "submittable": True,
    },
    "L4": {
        "allowed": ("查看完整示范解答", "提交草稿检查"),
        "forbidden": ("直接提交该内容",),
        "submittable": False,
    },
}


def level_rules(level: str) -> dict:
    rules = LEVEL_RULES.get(str(level or ""))
    if rules is None:
        raise TutorGuideError("TUTOR_GUIDE_BAD_LEVEL", f"帮助级别不合法：{level}")
    return {
        "allowed": list(rules["allowed"]),
        "forbidden": list(rules["forbidden"]),
        "submittable": bool(rules["submittable"]),
    }


def ensure_l4_marker(content: str) -> str:
    """L4 正文由系统强制加标注；模型内容已带时不重复加。"""
    text = str(content or "").strip()
    if text.startswith(L4_MARKER):
        return text
    if not text:
        return L4_MARKER
    return f"{L4_MARKER}\n\n{text}"


def _short(text, limit: int = 80) -> str:
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)] + "…"


def build_l1_content(assignment: dict, steps: list, step_seq=None) -> str:
    """L1 确定性拼装：仅给步骤拆解、产出物与知识点/联网参考出处，不调用模型。"""
    title = str((assignment or {}).get("title") or "作业").strip()
    parsed = (assignment or {}).get("parsed") or {}
    lines = [f"作业：{title}", "L1 提示（确定性拼装，未调用模型）："]

    chosen = []
    if step_seq is not None:
        try:
            seq_int = int(step_seq)
        except (TypeError, ValueError):
            seq_int = None
        chosen = [s for s in (steps or []) if int(s.get("seq") or 0) == seq_int]
    elif steps:
        chosen = list(steps)

    if not chosen:
        items = [str(x).strip() for x in (parsed.get("items") or []) if str(x).strip()]
        if not items:
            items = ["按作业要求完成作答"]
        for idx, item in enumerate(items, start=1):
            lines.append(f"步骤 {idx}：{item}")
            lines.append("  知识点：知识库暂无覆盖")
        return "\n".join(lines)

    for step in chosen:
        lines.append(f"步骤 {step.get('seq')}：{step.get('action')}")
        deliverable = str(step.get("deliverable") or "").strip()
        if deliverable:
            lines.append(f"  产出物：{deliverable}")
        points = step.get("knowledge_points") or []
        if points:
            for point in points:
                if not isinstance(point, dict):
                    continue
                lines.append(
                    f"  知识点：{point.get('item_id')}（出处：{point.get('provenance')}，"
                    f"相关度 {point.get('score')}）"
                )
        web_sources = [w for w in (step.get("web_sources") or []) if isinstance(w, dict)]
        if web_sources:
            for source in web_sources:
                lines.append(
                    f"  联网参考：{source.get('title') or source.get('url')}"
                    f"（{source.get('url')}）"
                )
        elif not points:
            lines.append("  知识点：知识库暂无覆盖")
    return "\n".join(lines)
