"""插件清单：视频知识化 · 抓取（组 video 的数据层与抓取工具）。"""

MANIFEST = {
    "id": "video.fetch",
    "version": "0.1.0",
    "title": "视频知识化 · 抓取",
    "owner": "W3",
    "description": "视频链接解析、下载、元信息与来源/段落记录（提供 video_fetch 与组内数据工具）",
    "domain": "video",
    "group": "video",
    "order": 150,
    "requires": [],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "models": "models.py:MODELS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
