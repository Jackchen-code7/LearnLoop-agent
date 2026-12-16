"""插件清单（设置插件）。"""

MANIFEST = {
    "id": "demo.settings",
    "version": "1.0.0",
    "title": "示例插件 · 设置分组",
    "owner": "平台组",
    "description": "演示设置页分组的声明式接入：不写前端，设置页自动出现本组",
    "domain": "demo",
    "order": 60,
    "entries": {
        "settings": "settings.py:SETTINGS",
    },
}
