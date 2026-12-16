"""插件清单：知识库存储层（组 kb，依赖链最底层）。

组 kb 的前端入口由 kb.entry 提供；本插件不声明 frontend_entry，
但通过 kb.embed → kb.search → kb.qa → kb.entry 的 requires 链位于入口闭包内。
"""

MANIFEST = {
    "id": "kb.store",
    "version": "0.1.0",
    "title": "知识库 · 存储",
    "owner": "W1",
    "description": "知识条目与向量表的存储、读取、分页查询与统计（组 kb 的底层仓储）",
    "domain": "kb",
    "group": "kb",
    "order": 100,
    "requires": [],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "models": "models.py:MODELS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
