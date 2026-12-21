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


_BREAK = re.compile(r"[。！？；.!?;\n ]")


def _pieces(text, target, maximum):
    """优先在目标附近的句末换块。连续长串用字符边界兜底。"""
    start = 0
    while len(text) - start > maximum:
        cut = start + target
        lower = start + max(1, target // 2) - 1
        upper = start + min(maximum, target + target // 2)
        boundaries = (match.end() for match in _BREAK.finditer(text, lower, upper))
        end = min(boundaries, key=lambda pos: abs(pos - cut), default=cut)
        part = text[start:end].strip()
        if part:
            yield part
        start = end
    if last := text[start:].strip():
        yield last


def pack(passages, target: int, maximum: int):
    if not 0 < target <= maximum:
        raise DomainError("INGEST_CHUNK_FAILED", "请将目标长度设为 1 到硬上限之间的整数")

    pending = None
    for passage in passages:
        for part in _pieces(passage.text, target, maximum):
            # 页面是独立的定位单位，跨页合并会让知识库引用偏离原文。
            if (pending and pending.unit == passage.unit == "para"
                    and passage.start == pending.end + 1
                    and len(pending.text) + 2 + len(part) <= target):
                pending.text += "\n\n" + part
                pending.end = passage.end
                continue
            if pending:
                yield pending
            pending = Passage(part, passage.unit, passage.start, passage.end)
    if pending:
        yield pending


def build_chunks(file_id, blocks, target, maximum):
    """W1 以出处为唯一键，只接受 page/para 整数。续块另编号，原位置独立保留。"""
    passages = clean_blocks(blocks)
    next_para = 1 + max((row.end for row in passages if row.unit == "para"), default=0)
    seen = set()
    chunks = []
    locations = []
    for row in pack(passages, target, maximum):
        key = f"{row.unit}={row.start}"
        if key in seen:
            key = f"para={next_para}"
            next_para += 1
        seen.add(key)
        chunks.append({"text": row.text, "provenance": f"{file_id}#{key}"})
        locations.append({"unit": row.unit, "start": row.start, "end": row.end})
    return chunks, locations
