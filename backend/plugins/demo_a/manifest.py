"""插件清单（空白插件 A）。

未声明 group → 自身成组（组键 = demo.a）。
frontend_entry: True → 本组唯一的前端功能界面由本插件提供。
"""

MANIFEST = {
    "id": "demo.a",
    "version": "0.1.0",
    "title": "空白插件 A",
    "owner": "平台组",
    "description": "单插件成组的最小示例：一个健康项 + 一个空白功能界面",
    "domain": "demo",
    "order": 520,
    "frontend": "demo_a",
    "frontend_entry": True,
    "entries": {
        "health": "health.py:ITEMS",
    },
}
