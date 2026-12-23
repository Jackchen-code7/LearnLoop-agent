"""时间戳分块：把保留的转写段落合并为 ~800 字、上限 1500 字的连续块。

出处约定（W1 `kb_ingest_chunks` 的 video provenance，秒）：
    `<source_id>#t=<起>-<止>`

要点：
- 每块都是若干连续段落的合并，文本以换行连接；
- 时间区间取块内首段起点与末段终点；
- provenance 的秒取整数（与契约示例一致），并保证整篇唯一（极短块取整后会撞车，
  冲突时把结束秒顺延到未被使用为止）。
"""

TARGET_CHARS = 800
MAX_CHARS = 1500
_SENTENCE_ENDS = "。！？；…!?;\n"


def _split_long_text(text: str, start: float, end: float, max_chars: int) -> list[tuple[str, float, float]]:
    """把单段超长文本按句子/硬切拆成 <= max_chars 的片段，并按字符比例分配时间。"""
    if len(text) <= max_chars:
        return [(text, start, end)]
    pieces: list[str] = []
    pos = 0
    total = len(text)
    while pos < total:
        if total - pos <= max_chars:
            pieces.append(text[pos:])
            break
        window = text[pos:pos + max_chars]
        idx = -1
        for punct in _SENTENCE_ENDS:
            idx = max(idx, window.rfind(punct))
        cut = pos + idx + 1 if idx >= max_chars * 0.5 else pos + max_chars
        if cut <= pos:
            cut = pos + max_chars
        piece = text[pos:cut].strip()
        if piece:
            pieces.append(piece)
        pos = cut
    result: list[tuple[str, float, float]] = []
    cursor = 0
    span = max(0.0, end - start)
    for piece in pieces:
        t0 = start + span * (cursor / max(1, total))
        cursor += len(piece)
        t1 = start + span * (cursor / max(1, total))
        if t1 < t0:
            t1 = t0
        result.append((piece, t0, t1))
    return result


def _provenance(source_id: str, start: float, end: float, used: set) -> str:
    s = max(0, int(start))
    e = int(round(end))
    if e <= s:
        e = s + 1
    while (s, e) in used:
        e += 1
    used.add((s, e))
    return f"{source_id}#t={s}-{e}"


def build_chunks(source_id: str, segments, *, target: int = TARGET_CHARS,
                 max_chars: int = MAX_CHARS) -> list[dict]:
    """把段落列表切分为带 provenance 的时间戳分块。

    segments 每项需含 text、start_sec（或 start）、end_sec（或 end）。
    """
    source_id = str(source_id or "").strip()
    target = max(1, int(target))
    max_chars = max(target, int(max_chars))
    chunks: list[dict] = []
    used: set = set()

    buf: list[str] = []
    buf_chars = 0
    start: float | None = None
    end: float | None = None

    def flush() -> None:
        nonlocal buf, buf_chars, start, end
        if not buf:
            return
        text = "\n".join(buf).strip()
        if text:
            chunks.append({
                "seq": len(chunks) + 1,
                "text": text,
                "start_sec": round(float(start or 0.0), 3),
                "end_sec": round(float(end or 0.0), 3),
                "provenance": _provenance(source_id, float(start or 0.0),
                                          float(end or 0.0), used),
            })
        buf = []
        buf_chars = 0
        start = None
        end = None

    for seg in segments or []:
        if not isinstance(seg, dict):
            continue
        raw_text = str(seg.get("text") or "").strip()
        if not raw_text:
            continue
        s = float(seg.get("start_sec", seg.get("start", 0.0)) or 0.0)
        e = float(seg.get("end_sec", seg.get("end", s)) or s)
        if e < s:
            e = s
        for piece, ps, pe in _split_long_text(raw_text, s, e, max_chars):
            add_len = len(piece) + (1 if buf else 0)
            if buf and (buf_chars >= target or buf_chars + add_len > max_chars):
                flush()
            if not buf:
                start = ps
            buf.append(piece)
            buf_chars = len("\n".join(buf))
            end = pe if end is None else max(end, pe)
    flush()
    return chunks
