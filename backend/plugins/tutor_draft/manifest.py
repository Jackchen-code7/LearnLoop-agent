"""插件清单：作业辅导 · 草稿检查（L3+，只追加不修改）。"""

MANIFEST = {
    "id": "tutor.draft",
    "version": "0.1.0",
    "title": "作业辅导 · 草稿检查",
    "owner": "W4",
    "description": "L3 及以上级别的草稿问题检查；只返回 problems/questions，草稿只追加不修改",
    "domain": "tutor",
    "group": "tutor",
    "order": 230,
    "requires": ["tutor.guide"],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "models": "models.py:MODELS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
