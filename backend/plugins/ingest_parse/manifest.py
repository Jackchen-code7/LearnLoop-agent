MANIFEST = {
    "id": "ingest.parse",
    "version": "0.1.0",
    "title": "资料摄入 · 解析",
    "description": "识别文档格式，提取带页码或段落位置的文本",
    "owner": "W2",
    "domain": "ingest",
    "group": "ingest",
    "order": 150,
    "requires": [],
    "entries": {
        "errors": "errors.py:ERRORS",
        "settings": "settings.py:SETTINGS",
        "tools": "tools.py:TOOLS",
    },
}
