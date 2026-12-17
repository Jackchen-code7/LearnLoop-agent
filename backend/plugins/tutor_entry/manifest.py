"""插件清单：作业辅导入口（组 tutor 唯一前端入口，提供接口与 tutoring 任务）。"""

MANIFEST = {
    "id": "tutor.entry",
    "version": "0.1.0",
    "title": "作业辅导",
    "owner": "W4",
    "description": "作业辅导界面入口：作业/规划/草稿 HTTP 接口与 tutoring 任务编排",
    "domain": "tutor",
    "group": "tutor",
    "order": 240,
    "frontend": "tutor_entry",
    "frontend_entry": True,
    "requires": ["tutor.guide", "tutor.draft"],
    "overrides": [],
    "entries": {
        "api": "api.py:bp",
        "tasks": "tasks.py:TASKS",
        "errors": "errors.py:ERRORS",
        "health": "health.py:ITEMS",
    },
}
