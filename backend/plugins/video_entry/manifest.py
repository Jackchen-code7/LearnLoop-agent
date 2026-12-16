"""插件清单：视频知识化入口（组 video 唯一前端入口，提供接口与 video_ingest 任务）。"""

MANIFEST = {
    "id": "video.entry",
    "version": "0.1.0",
    "title": "视频知识化",
    "owner": "W3",
    "description": "视频知识化界面入口：来源管理接口与 fetch→transcribe→chunk→入库 任务编排",
    "domain": "video",
    "group": "video",
    "order": 170,
    "frontend": "video_entry",
    "frontend_entry": True,
    "requires": ["video.transcribe", "kb.store", "kb.embed"],
    "overrides": [],
    "entries": {
        "api": "api.py:bp",
        "tasks": "tasks.py:TASKS",
        "errors": "errors.py:ERRORS",
        "health": "health.py:ITEMS",
    },
}
