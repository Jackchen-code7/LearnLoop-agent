"""插件清单（空白插件 D，组的入口）。

依赖关系决定界面归属：
  demo.d requires [demo.c, demo.e]
  demo.c requires [demo.b]
因此 demo.b / demo.c / demo.e 都在 demo.d 的依赖闭包内，可作为同组成员。
"""

MANIFEST = {
    "id": "demo.d",
    "version": "0.1.0",
    "title": "空白插件 D",
    "owner": "平台组",
    "description": "依赖链演示的组入口：依赖 demo.c 与 demo.e，提供该组唯一界面",
    "domain": "demo",
    "group": "demo_chain",
    "order": 532,
    "frontend": "demo_d",
    "frontend_entry": True,
    "requires": ["demo.c", "demo.e"],
    "entries": {
        "health": "health.py:ITEMS",
    },
}
