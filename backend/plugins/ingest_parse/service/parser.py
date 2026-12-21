"""解析上传目录中的文件。返回原始定位，清洗与分块交给 ingest.chunk。"""

from pathlib import Path

from core.host import DomainError, file_path, get_logger

from ..settings import allowed_forms
from .office import read_docx, read_pptx
from .plain import read_paragraphs


def read_pdf(path, warnings):
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            yield page.extract_text() or ""
            page.close()


_READERS = {
    "txt": read_paragraphs,
    "md": read_paragraphs,
    "docx": read_docx,
    "pptx": read_pptx,
    "pdf": read_pdf,
}
_PACKAGES = {"docx": "python-docx", "pptx": "python-pptx", "pdf": "pdfplumber"}


def parse(file_id: str) -> dict:
    stored = file_path(file_id)
    if not stored:
        raise DomainError("INGEST_FILE_MISSING")
    path = Path(stored)
    form = path.suffix.lower().lstrip(".")
    enabled = allowed_forms()
    if form not in enabled:
        raise DomainError("INGEST_UNSUPPORTED_FORM", "允许格式为 " + "、".join(sorted(enabled)))
    position = "page" if form in ("pdf", "pptx") else "para"
    warnings = []
    blocks = []
    try:
        for number, raw in enumerate(_READERS[form](path, warnings), start=1):
            text = raw.strip()
            if text:
                blocks.append({"text": text, "provenance": f"{file_id}#{position}={number}"})
            elif position == "page":
                warnings.append(f"第 {number} 页没有可提取的文字，可能需要先做文字识别。")
    except DomainError:
        raise
    except FileNotFoundError as exc:
        raise DomainError("INGEST_FILE_MISSING") from exc
    except ImportError as exc:
        raise DomainError("INGEST_PARSE_FAILED", f"请安装或升级 {_PACKAGES[form]}") from exc
    except UnicodeDecodeError as exc:
        raise DomainError("INGEST_PARSE_FAILED", "无法识别文本编码，请将文件另存为 UTF-8") from exc
    except Exception as exc:
        # 各文件库的损坏、加密等异常类型不同，统一给用户可操作的提示。
        get_logger("ingest.parse").warning("解析 %s 失败", file_id, exc_info=True)
        raise DomainError("INGEST_PARSE_FAILED", f"请确认 {form.upper()} 文件可正常打开且未加密") from exc
    if not blocks:
        raise DomainError("INGEST_EMPTY_CONTENT")
    return {"title": path.name, "form": form, "blocks": blocks, "warnings": warnings}
