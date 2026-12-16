"""E9 健康项：问答依赖（检索工具与模型网关密钥）是否就绪。"""

from core.host import HealthItem, llm_available, resolve_tool


def _check() -> tuple[bool, str]:
    notes: list = []
    ok = True
    if resolve_tool("kb_search") is None:
        ok = False
        notes.append("工具 kb_search 未注册（kb.search 未启用）")
    else:
        notes.append("检索工具 kb_search 可用")
    if llm_available():
        notes.append("模型密钥已配置")
    else:
        ok = False
        notes.append("未配置模型密钥（MKAP_LLM_API_KEY），检索仍可用但问答不可用")
    return ok, "；".join(notes)


ITEMS = [HealthItem(name="kb_qa_llm", check=_check, order=53)]
