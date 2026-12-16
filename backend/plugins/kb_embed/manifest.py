"""插件清单：知识库向量化层（组 kb，依赖 kb.store）。"""

MANIFEST = {
    "id": "kb.embed",
    "version": "0.1.0",
    "title": "知识库 · 向量化",
    "owner": "W1",
    "description": "本地向量模型编码、知识条目入库与索引重建（声明 kb 设置组）",
    "domain": "kb",
    "group": "kb",
    "order": 110,
    "requires": ["kb.store"],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "settings": "settings.py:SETTINGS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
