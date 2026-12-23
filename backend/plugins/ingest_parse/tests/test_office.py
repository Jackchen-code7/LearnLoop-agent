import pytest

from plugins.ingest_parse.service.office import read_docx, read_pptx


def test_docx_table_order(tmp_path):
    docx = pytest.importorskip("docx")
    path = tmp_path / "实验.docx"
    doc = docx.Document()
    doc.add_paragraph("实验结果")
    row = doc.add_table(rows=1, cols=2).rows[0]
    row.cells[0].text = "温度"
    row.cells[1].text = "25℃"
    doc.add_paragraph("实验结论")
    doc.save(path)
    assert list(read_docx(path, [])) == ["实验结果", "温度 | 25℃", "实验结论"]


def test_pptx_retains_slide_numbers(tmp_path):
    pptx = pytest.importorskip("pptx")
    path = tmp_path / "课件.pptx"
    deck = pptx.Presentation()
    deck.slides.add_slide(deck.slide_layouts[6])
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.shapes.add_textbox(0, 0, 1000, 1000).text = "质量守恒定律"
    slide.shapes.add_table(1, 1, 0, 0, 1000, 1000).table.cell(0, 0).text = "实验"
    deck.save(path)
    assert list(read_pptx(path, [])) == ["", "质量守恒定律\n实验"]
