"""插件清单：作业辅导 · 解析（组 tutor 的数据底座，声明 tutor 设置组）。"""

MANIFEST = {
    "id": "tutor.parse",
    "version": "0.1.0",
    "title": "作业辅导 · 解析",
    "owner": "W4",
    "description": "解析作业要求（文本/文档/截图），持久化作业记录并声明 tutor 设置组",
    "domain": "tutor",
    "group": "tutor",
    "order": 200,
    "requires": [],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "models": "models.py:MODELS",
        "settings": "settings.py:SETTINGS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
