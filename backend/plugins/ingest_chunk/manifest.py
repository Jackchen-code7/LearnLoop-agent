MANIFEST = {
    "id": "ingest.chunk",
    "version": "0.1.0",
    "title": "资料摄入 · 分块",
    "owner": "W2",
    "description": "清洗原文，构造带唯一出处的知识库分块",
    "domain": "ingest",
    "group": "ingest",
    "order": 160,
    "requires": ["ingest.parse"],
    "entries": {
        "errors": "errors.py:ERRORS",
        "tools": "tools.py:TOOLS",
    },
}
