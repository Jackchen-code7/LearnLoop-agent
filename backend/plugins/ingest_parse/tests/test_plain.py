import pytest

from core.host import DomainError
from plugins.ingest_parse import errors  # noqa: F401  独立运行时登记公共错误码
from plugins.ingest_parse.service.plain import read_paragraphs


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "gb18030"])
def test_text_encoding_and_paragraphs(tmp_path, encoding):
    path = tmp_path / "笔记.md"
    path.write_bytes("物理\r\n公式\r\n  \r\n光速".encode(encoding))
    warnings = []
    assert list(read_paragraphs(path, warnings)) == ["物理\n公式", "光速"]
    assert bool(warnings) == (encoding == "gb18030")


def test_binary_mislabeled_as_text(tmp_path):
    path = tmp_path / "错误.txt"
    path.write_bytes(b"abc\x00def")
    with pytest.raises(DomainError, match="二进制"):
        list(read_paragraphs(path, []))
