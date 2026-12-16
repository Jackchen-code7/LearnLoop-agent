"""插件清单（前端插件）。

后端没有自己的业务扩展点，所以 entries 只放一个健康项，
但 frontend 字段告诉平台"这个插件在前端还有内容"，
`/api/platform/plugins` 会把它列出来，避免出现"后端看不见的插件"。
"""

MANIFEST = {
    "id": "demo.page",
    "version": "1.0.0",
    "title": "示例插件 · 页面",
    "owner": "平台组",
    "description": "演示前端插件：自动出现在侧栏导航，无需改平台路由文件",
    "domain": "demo",
    "frontend": "demo_page",
    "entries": {
        "health": "health.py:ITEMS",
    },
}
