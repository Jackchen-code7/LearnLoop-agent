"""插件清单：作业辅导 · 分级指导（L1–L4、级别留痕、弱项汇总）。"""

MANIFEST = {
    "id": "tutor.guide",
    "version": "0.1.0",
    "title": "作业辅导 · 分级指导",
    "owner": "W4",
    "description": "L1–L4 分级指导、级别切换留痕与面向 W5 的弱项汇总",
    "domain": "tutor",
    "group": "tutor",
    "order": 220,
    "requires": ["tutor.plan"],
    "overrides": [],
    "entries": {
        "api": "api.py:bp",
        "errors": "errors.py:ERRORS",
        "models": "models.py:MODELS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
