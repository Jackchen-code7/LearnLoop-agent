"""E9 健康项：分级指导依赖与模型配置状态。"""

from core.host import HealthItem, llm_available, resolve_tool


def _check() -> tuple[bool, str]:
    missing = [
        name
        for name in ("tutor_plan_get_steps", "tutor_parse_get_assignment")
        if resolve_tool(name) is None
    ]
    if missing:
        return False, f"依赖内部工具未注册：{', '.join(missing)}"
    if resolve_tool("tutor_guide") is None:
        return False, "工具 tutor_guide 未注册"
    model_note = "已配置" if llm_available() else "未配置（仅 L1 可用，L2–L4 返回可读错误）"
    return True, f"分级指导可用；L2–L4 模型：{model_note}"


ITEMS = [HealthItem(name="tutor_guide_ready", check=_check, order=62)]
