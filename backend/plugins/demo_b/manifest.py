"""插件清单（空白插件 B）。

group 声明它属于 demo_chain；未声明 frontend_entry，因此不提供界面。
"""

MANIFEST = {
    "id": "demo.b",
    "version": "0.1.0",
    "title": "空白插件 B",
    "owner": "平台组",
    "description": "依赖链底层：无依赖、无界面，被 demo.c 依赖",
    "domain": "demo",
    "group": "demo_chain",
    "order": 530,
    "entries": {
        "health": "health.py:ITEMS",
    },
}
