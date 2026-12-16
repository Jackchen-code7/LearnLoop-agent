"""kb.qa 纯逻辑单测：上下文编号、JSON 解析、引用映射与校验。"""

import json
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.kb_qa.service.qa import (  # noqa: E402
    build_context,
    citations_from_marks,
    extract_content,
    parse_json_block,
    resolve_citations,
)

_HITS = [
    {"item_id": "id-1", "text": "苹果是一种水果。", "provenance": "m#page=1", "source_type": "document"},
    {"item_id": "id-2", "text": "香蕉是黄色的。", "provenance": "m#page=2", "source_type": "document"},
]


def test_build_context_numbers_hits():
    context, used = build_context(_HITS)
    assert used == _HITS
    assert "[1]" in context and "m#page=1" in context
    assert "[2]" in context and "m#page=2" in context


def test_build_context_truncates_on_item_boundary():
    hits = [dict(hit, text="长文本" * 100) for hit in _HITS]
    context, used = build_context(hits, max_chars=200)
    assert len(used) == 1
    assert "[2]" not in context


def test_resolve_citations_maps_index_and_item_id():
    cites = resolve_citations([1, 2, 2], _HITS)
    assert cites == [
        {"item_id": "id-1", "provenance": "m#page=1"},
        {"item_id": "id-2", "provenance": "m#page=2"},
    ]
    assert resolve_citations(["id-2", "2"], _HITS) == [
        {"item_id": "id-2", "provenance": "m#page=2"}
    ]


def test_resolve_citations_discards_invalid():
    assert resolve_citations([0, 99, -1, True, "nope", None], _HITS) == []
    assert resolve_citations([], _HITS) == []
    assert resolve_citations([1], []) == []


def test_citations_from_marks_are_bounded():
    assert citations_from_marks("苹果[1]，香蕉[9]和[2]。", _HITS) == [
        {"item_id": "id-1", "provenance": "m#page=1"},
        {"item_id": "id-2", "provenance": "m#page=2"},
    ]


def test_parse_json_block_tolerates_fence_and_noise():
    payload = {"answer": "苹果[1]", "citations": [1], "sufficient": True}
    text = json.dumps(payload, ensure_ascii=False)
    assert parse_json_block(text) == payload
    assert parse_json_block(f"```json\n{text}\n```") == payload
    assert parse_json_block(f"这是回答：{text}") == payload
    assert parse_json_block("不是 JSON") is None


def test_extract_content_supports_object_and_dict():
    class _Msg:
        content = "文本"

    class _Resp:
        message = _Msg()

    assert extract_content(_Resp()) == "文本"
    assert extract_content({"message": {"content": "字典"}}) == "字典"
    assert extract_content("直接字符串") == "直接字符串"
    assert extract_content({"message": _Msg()}) == "文本"
    assert extract_content(None) == ""
