"""插件清单：知识库检索增强问答层（组 kb，依赖 kb.search）。"""

MANIFEST = {
    "id": "kb.qa",
    "version": "0.1.0",
    "title": "知识库 · 问答",
    "owner": "W1",
    "description": "检索增强问答：答案带引用，知识库无覆盖时如实告知且不调用模型",
    "domain": "kb",
    "group": "kb",
    "order": 130,
    "requires": ["kb.search"],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
