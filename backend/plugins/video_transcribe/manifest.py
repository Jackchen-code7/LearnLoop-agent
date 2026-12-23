"""插件清单：视频知识化 · 转写（声明 video 设置组，提供 video_transcribe 与分块工具）。"""

MANIFEST = {
    "id": "video.transcribe",
    "version": "0.1.0",
    "title": "视频知识化 · 转写",
    "owner": "W3",
    "description": "本地语音转写、质量校验、时间戳分块（声明 video 设置组）",
    "domain": "video",
    "group": "video",
    "order": 160,
    "requires": ["video.fetch"],
    "overrides": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "settings": "settings.py:SETTINGS",
        "tools": "tools.py:TOOLS",
        "health": "health.py:ITEMS",
    },
}
