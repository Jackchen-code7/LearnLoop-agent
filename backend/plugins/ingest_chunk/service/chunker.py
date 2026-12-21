"""先按原文位置整理块，按字符预算合并短段或拆开过长文本。"""

import re
from dataclasses import dataclass

from core.host import DomainError


@dataclass
class Passage:
    text: str
    unit: str
    start: int
    end: int


def clean_blocks(blocks: list) -> list[Passage]:
    if not isinstance(blocks, list):
        raise DomainError("INGEST_CHUNK_FAILED", "chunks 必须是数组")
    result = []
    for index, block in enumerate(blocks, 1):
        if not isinstance(block, dict) or not isinstance(block.get("text"), str):
            raise DomainError("INGEST_CHUNK_FAILED", f"第 {index} 块缺少文本")
        text = re.sub(r"[ \t\u00a0]+", " ", block["text"].replace("\x00", ""))
        text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
        if not text:
            continue
        location = str(block.get("provenance", "")).rsplit("#", 1)[-1]
        match = re.fullmatch(r"(page|para)=([1-9][0-9]{0,9})", location)
        if not match:
            raise DomainError("INGEST_CHUNK_FAILED", f"第 {index} 块缺少有效的页码或段落号")
        unit, number = match.groups()
        result.append(Passage(text, unit, int(number), int(number)))
    if not result:
        raise DomainError("INGEST_EMPTY_CONTENT")
    return result
