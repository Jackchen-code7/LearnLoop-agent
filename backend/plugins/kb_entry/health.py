"""E9 健康项：知识库接口依赖的工具是否都已注册。"""

from core.host import HealthItem, resolve_tool

_REQUIRED_TOOLS = (
    "kb_search",
    "kb_ask",
    "kb_reindex",
    "kb_store_list_items",
    "kb_store_get_item",
    "kb_store_stats",
)


def _check() -> tuple[bool, str]:
    missing = [name for name in _REQUIRED_TOOLS if resolve_tool(name) is None]
    if missing:
        return False, "知识库接口依赖的工具未注册：" + "、".join(missing)
    return True, "知识库接口就绪：/api/plugins/kb.entry（检索 / 问答 / 浏览 / 状态）"


ITEMS = [HealthItem(name="kb_entry_api", check=_check, order=54)]
