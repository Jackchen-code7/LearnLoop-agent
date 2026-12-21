"""按正文顺序读取 Office 文档，保留表格、组合形状与空页的位置。"""

from zipfile import ZipFile

from core.host import DomainError


def _check_package(path, main_part):
    # Office 解析库会在内存展开压缩包，先限制展开体积。
    with ZipFile(path) as package:
        if main_part not in package.namelist():
            raise DomainError("INGEST_PARSE_FAILED", "文档结构与扩展名不一致，请重新另存为对应格式")
        if sum(item.file_size for item in package.infolist()) > 512 * 1024 * 1024:
            raise DomainError("INGEST_PARSE_FAILED", "文档解压后超过 512 MB，请拆分或压缩图片后上传")


def _rows(table):
    for row in table.rows:
        cells = [cell.text.strip() for cell in row.cells]
        if any(cells):
            yield " | ".join(cells)


def read_docx(path, warnings):
    from docx import Document
    from docx.table import Table

    _check_package(path, "word/document.xml")
    document = Document(path)
    if not hasattr(document, "iter_inner_content"):
        raise DomainError("INGEST_PARSE_FAILED", "请将 python-docx 升级至 1.1 或以上")
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            yield from _rows(block)
        else:
            yield block.text


def _slide_text(shapes):
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _slide_text(shape.shapes)
        elif shape.has_table:
            yield from _rows(shape.table)
        elif shape.has_text_frame and shape.text.strip():
            yield shape.text.strip()


def read_pptx(path, warnings):
    from pptx import Presentation

    _check_package(path, "ppt/presentation.xml")
    for slide in Presentation(path).slides:
        yield "\n".join(_slide_text(slide.shapes))
