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
