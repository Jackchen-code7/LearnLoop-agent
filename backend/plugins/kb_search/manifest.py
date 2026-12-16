"""插件清单：知识库语义检索层（组 kb，依赖 kb.embed）。"""

MANIFEST = {
    "id": "kb.search",
    "version": "0.1.0",
    "title": "知识库 · 语义检索",
    "owner": "W1",
    "description": "对知识库条目做语义检索，返回带出处与相关度的命中列表",
    "domain": "kb",
    "group": "kb",
    "order": 120,
    "requires": ["kb.embed"],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
