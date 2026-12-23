# ingest.parse · 资料解析

W2 的解析插件，提供 `ingest` 设置组和 `ingest_parse` 工具。普通文本和 Markdown 只用标准库。需要 Office 或 PDF 时，在启动后端的同一 Python 环境里执行

```powershell
python -m pip install "python-docx>=1.1" python-pptx pdfplumber
```

设置里的 `ingest.allowed_forms` 默认是 `docx,pptx,pdf,md,txt`。分块目标为 800 字符，硬上限为 1500 字符，支持在设置页调整。

传入平台上传接口返回的 `file_id`。输出包含 `title`、`form`、`warnings` 和 `blocks`。每个块都带有 `text` 和 `provenance`。

- PDF 和 PPTX 按物理页码定位，纯图片页会提示先做文字识别。
- DOCX 按正文和表格行的原顺序计数。TXT 和 Markdown 按空行分段。
- 定位从 1 开始。插件只读取可提取的文字，扫描件需要先做 OCR。
