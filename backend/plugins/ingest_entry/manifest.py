MANIFEST = {
    "id": "ingest.entry",
    "version": "0.1.0",
    "title": "资料库",
    "description": "上传课件，按页或段落预览并写入知识库",
    "owner": "W2",
    "domain": "ingest",
    "group": "ingest",
    "frontend_entry": True,
    "frontend": "ingest_entry",
    "requires": ["ingest.chunk", "kb.store"],
    "order": 170,
    "entries": {
        "models": "models.py:MODELS",
        "tasks": "tasks.py:TASKS",
        "api": "api.py:bp",
        "health": "health.py:ITEMS",
    },
}
