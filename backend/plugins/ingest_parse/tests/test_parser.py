from pathlib import Path

import pytest

from core.host import DomainError
from plugins.ingest_parse.service import parser


def test_pdf_pages_and_blank_page_warning(tmp_path, monkeypatch):
    pytest.importorskip("pdfplumber")
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    path = tmp_path / "notes.PDF"
    doc = canvas.Canvas(str(path))
    doc.drawString(10, 100, "First")
    doc.showPage()
    doc.showPage()
    doc.drawString(10, 100, "Third")
    doc.save()
    monkeypatch.setattr(parser, "file_path", lambda _: str(path))
    monkeypatch.setattr(parser, "allowed_forms", lambda: {"pdf"})
    result = parser.parse("demo")
    assert result["blocks"] == [
        {"text": "First", "provenance": "demo#page=1"},
        {"text": "Third", "provenance": "demo#page=3"},
    ]
    assert "第 2 页" in result["warnings"][0]


def test_format_disabled_before_reading(monkeypatch):
    monkeypatch.setattr(parser, "file_path", lambda _: Path("example.docx"))
    monkeypatch.setattr(parser, "allowed_forms", lambda: {"txt"})
    with pytest.raises(DomainError, match="允许格式"):
        parser.parse("demo")
