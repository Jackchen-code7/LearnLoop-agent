from core.host import HealthItem, resolve_tool


def _check():
    tools = ("ingest_parse", "ingest_chunk", "kb_ingest_chunks")
    missing = [name for name in tools if resolve_tool(name) is None]
    if missing:
        return False, "请启用以下工具所属的插件：" + "、".join(missing)
    return True, "解析、分块和知识库写入工具均已注册"


ITEMS = [HealthItem(name="ingest_entry_ready", check=_check, order=65)]
