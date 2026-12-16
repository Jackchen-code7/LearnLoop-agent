"""插件清单：9 个扩展点全声明。

依赖分两种，写在这里区别明显：
  - `requires`：没有它就加载不了（本插件依赖 demo.hello 的 demo_echo 工具）
  - `overrides`：要替换谁（本插件不替换任何插件）
"""

MANIFEST = {
    "id": "demo.full",
    "version": "1.0.0",
    "title": "示例插件 · 契约自证",
    "owner": "平台组",
    "description": "把工具/接口/设置/任务/表/错误码/健康项全部用一遍，作为 CI 冒烟测试",
    "domain": "demo",
    "order": 70,
    "requires": ["demo.hello", "demo.settings"],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "models": "models.py:MODELS",
        "tools": "tools.py:TOOLS",
        "tasks": "tasks.py:TASKS",
        "api": "api.py:bp",
        "settings": "settings.py:SETTINGS",
        "health": "health.py:ITEMS",
    },
}
