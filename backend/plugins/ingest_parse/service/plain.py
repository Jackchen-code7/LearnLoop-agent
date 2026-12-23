"""TXT / Markdown 按空行分段，保留段落内部的换行。"""

import codecs
import re
from pathlib import Path

from core.host import DomainError


def read_paragraphs(path: Path, warnings: list[str]):
    raw = path.read_bytes()
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("gb18030")
            warnings.append("已按 GB18030 解码，请核对中文内容。")
    if "\x00" in text or raw.startswith((b"PK\x03\x04", b"%PDF-")):
        raise DomainError("INGEST_PARSE_FAILED", "文件含二进制数据，请核对扩展名或另存为 UTF-8")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    yield from re.split(r"\n[ \t]*\n+", text.strip())
