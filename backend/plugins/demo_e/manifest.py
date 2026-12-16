"""插件清单（空白插件 E）。"""

MANIFEST = {
    "id": "demo.e",
    "version": "0.1.0",
    "title": "空白插件 E",
    "owner": "平台组",
    "description": "旁路依赖：无依赖、无界面，被 demo.d 直接依赖",
    "domain": "demo",
    "group": "demo_chain",
    "order": 533,
    "entries": {
        "health": "health.py:ITEMS",
    },
}
