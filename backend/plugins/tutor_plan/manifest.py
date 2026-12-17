"""插件清单：作业辅导 · 规划（拆步骤、关联知识点、覆盖自检）。"""

MANIFEST = {
    "id": "tutor.plan",
    "version": "0.1.0",
    "title": "作业辅导 · 规划",
    "owner": "W4",
    "description": "把作业要求拆成步骤，调用 kb_search 关联知识点与出处并做覆盖自检",
    "domain": "tutor",
    "group": "tutor",
    "order": 210,
    "requires": ["tutor.parse", "kb.search"],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "models": "models.py:MODELS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
