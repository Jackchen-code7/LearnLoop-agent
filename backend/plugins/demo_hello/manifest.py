"""插件清单：只写声明，不写逻辑。

四个扩展点各一行，加载器按这里的路径导入，不猜约定。
"""

MANIFEST = {
    "id": "demo.hello",
    "version": "1.0.0",
    "title": "示例插件 · Hello",
    "owner": "平台组",
    "description": "演示工具、接口、错误码、健康项四个扩展点的最小实现",
    "domain": "demo",
    "entries": {
        "errors": "errors.py:ERRORS",
        "tools": "tools.py:TOOLS",
        "api": "api.py:bp",
        "health": "health.py:ITEMS",
    },
}
