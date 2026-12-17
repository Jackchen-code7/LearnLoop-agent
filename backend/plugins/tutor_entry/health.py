"""E9 健康项：组内关键工具是否均已注册。"""

from core.host import HealthItem, resolve_tool

_REQUIRED_TOOLS = (
    "tutor_parse_assignment",
    "tutor_plan_steps",
    "tutor_guide",
    "tutor_review_draft",
    "tutor_expose_weakpoints",
)


def _check() -> tuple[bool, str]:
    missing = [name for name in _REQUIRED_TOOLS if resolve_tool(name) is None]
    if missing:
        return False, f"作业辅导工具未就绪，缺少：{', '.join(missing)}"
    return True, "作业辅导就绪：解析 / 规划 / 分级指导 / 草稿检查 / 弱项汇总工具均已注册"


ITEMS = [HealthItem(name="tutor_entry_ready", check=_check, order=64)]
