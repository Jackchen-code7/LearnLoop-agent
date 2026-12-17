"""E9 健康项：草稿检查工具与依赖可用性。"""

from core.host import HealthItem, resolve_tool


def _check() -> tuple[bool, str]:
    if resolve_tool("tutor_review_draft") is None:
        return False, "工具 tutor_review_draft 未注册"
    missing = [
        name
        for name in ("tutor_parse_get_assignment", "tutor_plan_get_step")
        if resolve_tool(name) is None
    ]
    if missing:
        return False, f"依赖内部工具未注册：{', '.join(missing)}"
    note = (
        "弱项上报可用"
        if resolve_tool("tutor_guide_record_weakpoint") is not None
        else "弱项上报不可用（草稿检查仍可用）"
    )
    return True, f"草稿检查可用（L3+ 可提交，只追加不修改）；{note}"


ITEMS = [HealthItem(name="tutor_draft_ready", check=_check, order=63)]
