"""tutor.parse 纯解析逻辑单测（不依赖数据库与真实模型）。"""

import sys
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.tutor_parse.service import parser as parser_service
from plugins.tutor_parse.service.errors import TutorParseError


def test_parse_text_splits_items_and_constraints():
    text = "1. 解释牛顿第二定律\n2. 计算滑块加速度\n要求：字数不超过500字，必须手写推导过程"
    items, constraints = parser_service.parse_text_content(text)
    assert items == ["解释牛顿第二定律", "计算滑块加速度"]
    assert any("字数不超过500字" in c for c in constraints)
    assert any("必须手写推导过程" in c for c in constraints)


def test_parse_text_empty_raises():
    with pytest.raises(TutorParseError) as exc:
        parser_service.parse_text_content("  \n\n ")
    assert exc.value.code == "TUTOR_PARSE_FAILED"


def test_parse_text_splits_single_line_sentences():
    items, constraints = parser_service.parse_text_content(
        "请阅读第三章内容；总结主要观点。字数不少于300字"
    )
    assert "总结主要观点" in items
    assert any("字数不少于300字" in c for c in constraints)


def test_read_document_utf8_and_gbk(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("1. 完成实验报告\n2. 回答课后习题", encoding="utf-8")
    text = parser_service.read_document(str(p))
    items, _ = parser_service.parse_text_content(text)
    assert items == ["完成实验报告", "回答课后习题"]

    g = tmp_path / "b.md"
    g.write_bytes("请写出证明过程。".encode("gb18030"))
    assert "证明过程" in parser_service.read_document(str(g))


def test_read_document_unsupported_format(tmp_path):
    p = tmp_path / "a.pdf"
    p.write_bytes(b"%PDF-1.4")
    with pytest.raises(TutorParseError) as exc:
        parser_service.read_document(str(p))
    assert exc.value.code == "TUTOR_PARSE_FAILED"
