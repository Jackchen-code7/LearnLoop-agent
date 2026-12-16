"""E9 健康项：向量索引是否可读。"""

from core.host import HealthItem, resolve_tool


def _check() -> tuple[bool, str]:
    tool = resolve_tool("kb_store_stats")
    if tool is None:
        return False, "内部工具 kb_store_stats 未注册（kb.store 未启用）"
    result = tool.run(ctx=None)
    if not result.ok:
        return False, f"索引不可用：{result.error_code} {result.error}"
    data = result.data or {}
    return True, (
        f"索引可读：{data.get('embeddings', 0)} 条向量，维度 {data.get('dim', 0)}"
        f"（条目 {data.get('items', 0)} 条）"
    )


ITEMS = [HealthItem(name="kb_search_index", check=_check, order=52)]
