"""插件清单（空白插件 C）。

requires 声明对本组底层 demo.b 的依赖；它在 demo.d 的依赖闭包内，
因此即使没有界面也不会被组校验判为"孤立成员"。
"""

MANIFEST = {
    "id": "demo.c",
    "version": "0.1.0",
    "title": "空白插件 C",
    "owner": "平台组",
    "description": "依赖链中间层：依赖 demo.b，被 demo.d 依赖，无界面",
    "domain": "demo",
    "group": "demo_chain",
    "order": 531,
    "requires": ["demo.b"],
    "entries": {
        "health": "health.py:ITEMS",
    },
}
