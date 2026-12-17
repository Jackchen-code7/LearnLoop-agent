"""作业要求解析：文本/文档为确定性规则，截图走多模态模型（未配置时明确失败）。"""

import base64
import json
import mimetypes
import re
from pathlib import Path

from core.host import llm_chat

from .errors import TutorParseError

SUPPORTED_DOC_EXTS = {".txt", ".md", ".markdown", ".text"}

_BULLET_RE = re.compile(
    r"^\s*(?:[-*•·]|\d+\s*[.、)）]|[（(]\s*\d+\s*[)）]|[一二三四五六七八九十]+\s*[、.）)])\s*"
)
_SPLIT_RE = re.compile(r"[。；;！!？?\n]+")
_CONSTRAINT_RE = re.compile(
    r"(必须|不得|不能|禁止|至少|不少于|不超过|至多|最多|字数|格式|截止|提交|要求|需|请|包括|包含)"
)


def _dedup(seq: list[str]) -> list[str]:
    return list(dict.fromkeys(s for s in (str(x).strip() for x in seq) if s))


def split_segments(text: str) -> list[str]:
    """把文本拆成有序句子/条目片段（去项目符号、去空、保序去重）。"""
    segments: list[str] = []
    for line in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = line.strip()
        if not line:
            continue
        line = _BULLET_RE.sub("", line).strip()
        if not line:
            continue
        parts = [p.strip() for p in _SPLIT_RE.split(line) if p.strip()]
        segments.extend(parts or [line])
    return _dedup(segments)


def parse_text_content(text: str) -> tuple[list[str], list[str]]:
    """确定性拆分作业要求：返回 (items, constraints)。

    - items：需要完成的条目（约束句若与其它条目并存则不混入步骤）；
    - constraints：含约束线索（必须/不得/字数/格式/截止/提交/要求等）的句子。
    解析不出任何有效内容时抛 TUTOR_PARSE_FAILED。
    """
    segments = split_segments(text)
    if not segments:
        raise TutorParseError("TUTOR_PARSE_FAILED", "未提取到有效的作业要求内容")
    constraints = [s for s in segments if _CONSTRAINT_RE.search(s)]
    if constraints and len(constraints) < len(segments):
        constraint_set = set(constraints)
        items = [s for s in segments if s not in constraint_set]
    else:
        items = list(segments)
    if not items:
        raise TutorParseError("TUTOR_PARSE_FAILED", "未提取到有效的作业要求内容")
    return _dedup(items), _dedup(constraints)


def derive_title(items: list[str], fallback_text: str = "") -> str:
    base = (items[0] if items else "") or str(fallback_text or "").strip().splitlines()[0:1]
    if isinstance(base, list):
        base = base[0] if base else ""
    text = str(base or "").strip()
    return text[:80]


def decode_document(raw: bytes) -> str:
    """按 UTF-8（含 BOM）优先、GB18030 兜底解码文档字节。"""
    if not raw:
        raise TutorParseError("TUTOR_PARSE_FAILED", "文档内容为空")
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise TutorParseError("TUTOR_PARSE_FAILED", "文档编码无法识别，请改为粘贴文字")


def read_document(path: str) -> str:
    """读取纯文本类文档并提取正文；格式不支持或读不出内容时抛 TUTOR_PARSE_FAILED。"""
    p = Path(str(path or ""))
    if not str(path or "").strip():
        raise TutorParseError("TUTOR_PARSE_FILE_NOT_FOUND", "文档路径为空")
    suffix = p.suffix.lower()
    if suffix and suffix not in SUPPORTED_DOC_EXTS:
        raise TutorParseError(
            "TUTOR_PARSE_FAILED",
            f"暂不支持 {suffix} 文档，请上传 txt/md 或改为粘贴文字",
        )
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise TutorParseError("TUTOR_PARSE_FILE_NOT_FOUND", f"文档读取失败：{exc}") from exc
    text = decode_document(raw)
    if not text.strip():
        raise TutorParseError("TUTOR_PARSE_FAILED", "未提取到有效的作业要求内容")
    return text


def _extract_json(text: str):
    content = str(text or "").strip()
    if content.startswith("```"):
        content = re.sub(r"^```[a-zA-Z]*\s*", "", content)
        content = re.sub(r"\s*```$", "", content)
    try:
        return json.loads(content)
    except (json.JSONDecodeError, TypeError):
        pass
    start, end = content.find("{"), content.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(content[start : end + 1])
        except json.JSONDecodeError:
            return None
    return None


def _clean_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    return _dedup([str(v) for v in value if str(v).strip()])


def parse_image_file(path: str, model: str, context_text: str = "") -> tuple[list[str], list[str]]:
    """调用多模态模型解析作业截图；模型失败/返回不可用时抛结构化错误。"""
    p = Path(str(path or ""))
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise TutorParseError("TUTOR_PARSE_FILE_NOT_FOUND", f"截图读取失败：{exc}") from exc
    if not raw:
        raise TutorParseError("TUTOR_PARSE_FAILED", "截图文件为空")
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    if not mime.startswith("image/"):
        mime = "image/png"
    encoded = base64.b64encode(raw).decode("ascii")
    messages = [
        {
            "role": "system",
            "content": (
                "你是作业要求解析器。只输出 JSON："
                '{"items": ["需要完成的条目"], "constraints": ["格式/字数/截止等约束"]}；'
                "不要编造截图中不存在的要求。"
            ),
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": "请解析截图中的作业要求，按约定 JSON 返回。"
                    + (f"\n补充文字：{context_text}" if str(context_text or "").strip() else ""),
                },
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}},
            ],
        },
    ]
    try:
        resp = llm_chat(messages, model=str(model), temperature=0.0, max_tokens=1200)
        message = (resp or {}).get("message")
        content = getattr(message, "content", "") if message is not None else ""
    except Exception as exc:  # noqa: BLE001
        raise TutorParseError("TUTOR_PARSE_LLM_FAILED", f"截图解析模型调用失败：{exc}") from exc
    payload = _extract_json(content)
    if not isinstance(payload, dict):
        raise TutorParseError("TUTOR_PARSE_LLM_FAILED", "截图解析模型返回格式无法识别")
    items = _clean_list(payload.get("items"))
    constraints = _clean_list(payload.get("constraints"))
    if not items:
        raise TutorParseError("TUTOR_PARSE_FAILED", "截图未解析出有效的作业要求")
    # 兜底：模型漏掉约束时按确定性规则补充
    if not constraints:
        constraints = [s for s in items if _CONSTRAINT_RE.search(s)]
    return items, constraints
