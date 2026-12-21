import pytest

from core.host import DomainError
from plugins.ingest_chunk.service.chunker import Passage, clean_blocks


def test_cleaning_keeps_source_position():
    blocks = [
        {"text": "\t ", "provenance": "doc#para=3"},
        {"text": " 标题 \r\n a\t b\x00\n", "provenance": "doc#para=4"},
    ]
    assert clean_blocks(blocks) == [Passage("标题\na b", "para", 4, 4)]


@pytest.mark.parametrize("blocks", [None, [], [1], [{"text": "abc", "provenance": "doc#t=1-2"}]])
def test_invalid_blocks(blocks):
    with pytest.raises(DomainError):
        clean_blocks(blocks)


def test_paragraph_ranges_and_page_boundaries():
    from plugins.ingest_chunk.service.chunker import pack

    rows = [Passage("分", "para", 1, 1), Passage("段", "para", 2, 2),
            Passage("A", "page", 1, 1), Passage("B", "page", 2, 2)]
    assert list(pack(rows, 6, 9)) == [Passage("分\n\n段", "para", 1, 2), *rows[2:]]


@pytest.mark.parametrize("target,maximum", [(1, 1), (3, 5), (8, 10)])
def test_long_page_preserves_every_character(target, maximum):
    from plugins.ingest_chunk.service.chunker import pack

    text = "先分句。再切开很长的段落！ABCDEFGHIJKLM"
    result = list(pack([Passage(text, "page", 3, 3)], target, maximum))
    assert "".join(row.text for row in result) == text
    assert all(0 < len(row.text) <= maximum and row.start == 3 for row in result)


def test_continuations_have_stable_unique_w1_keys():
    from plugins.ingest_chunk.service.chunker import build_chunks

    blocks = [
        {"text": "123456789", "provenance": "doc#page=2"},
        {"text": "abc", "provenance": "doc#para=1"},
    ]
    chunks, locations = build_chunks("doc", blocks, 4, 4)
    assert [item["provenance"] for item in chunks] == [
        "doc#page=2", "doc#para=2", "doc#para=3", "doc#para=1",
    ]
    assert locations[:3] == [{"unit": "page", "start": 2, "end": 2}] * 3
    assert build_chunks("doc", blocks, 4, 4) == (chunks, locations)
