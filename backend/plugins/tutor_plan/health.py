"""E9 健康项：知识库检索与步骤表可用性。"""

from core.host import HealthItem, resolve_tool


def _check() -> tuple[bool, str]:
    if resolve_tool("kb_search") is None:
        return False, "kb_search 未注册（kb.search 未启用）"
    tool = resolve_tool("tutor_plan_uncovered_steps")
    if tool is None:
        return False, "内部工具 tutor_plan_uncovered_steps 未注册"
    result = tool.run(ctx=None)
    if not result.ok:
        return False, f"步骤表不可读：{result.error_code} {result.error}"
    steps = (result.data or {}).get("steps", [])
    return True, f"kb_search 可用；步骤表可读，当前未覆盖步骤 {len(steps)} 个"


ITEMS = [HealthItem(name="tutor_plan_ready", check=_check, order=61)]
