"""插件清单：知识库入口插件（组 kb 的前端入口，提供接口与页面）。"""

MANIFEST = {
    "id": "kb.entry",
    "version": "0.1.0",
    "title": "知识库",
    "owner": "W1",
    "description": "知识库界面入口：检索 / 问答 / 浏览 / 状态，并提供知识库 HTTP 接口",
    "domain": "kb",
    "group": "kb",
    "order": 140,
    "frontend": "kb_entry",
    "frontend_entry": True,
    "requires": ["kb.qa", "kb.store"],
    "overrides": [],
    "entries": {
        "api": "api.py:bp",
        "errors": "errors.py:ERRORS",
        "health": "health.py:ITEMS",
    },
}
