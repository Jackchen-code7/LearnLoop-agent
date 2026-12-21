# ingest.parse · 资料解析

W2 的解析插件，提供 `ingest` 设置组和 `ingest_parse` 工具。普通文本和 Markdown 只用标准库。需要 Office 或 PDF 时，在启动后端的同一 Python 环境里执行

```powershell
python -m pip install "python-docx>=1.1" python-pptx pdfplumber
```

设置里的 `ingest.allowed_forms` 默认是 `docx,pptx,pdf,md,txt`。分块目标为 800 字符，硬上限为 1500 字符，支持在设置页调整。
