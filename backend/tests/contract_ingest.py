"""W2 交接契约。可从 backend 执行 python -m pytest tests/contract_ingest.py。"""

import io

import pytest

from core.host import resolve_tool, save_upload
from core.registry import settings as settings_reg
from werkzeug.datastructures import FileStorage


def upload_file(app, name, content):
    with app.app_context():
        return save_upload(FileStorage(stream=io.BytesIO(content), filename=name))["id"]


def invoke(app, tool, **params):
    with app.app_context():
        return resolve_tool(tool).run(None, **params)


class TestParse:
    def test_paragraphs(self, app):
        file_id = upload_file(app, "课件.MD", "光学\n\n光的折射".encode())
        parsed = invoke(app, "ingest_parse", file_id=file_id)
        assert parsed.ok
        assert parsed.data == {
            "title": "课件.MD", "form": "md", "warnings": [],
            "blocks": [
                {"text": "光学", "provenance": f"{file_id}#para=1"},
                {"text": "光的折射", "provenance": f"{file_id}#para=2"},
            ],
        }

    def test_failure_codes(self, app):
        missing = invoke(app, "ingest_parse", file_id="../missing")
        assert missing.error_code == "INGEST_FILE_MISSING"
        for filename, content, code in [
            ("空.txt", b" \n ", "INGEST_EMPTY_CONTENT"),
            ("附件.zip", b"invalid", "INGEST_UNSUPPORTED_FORM"),
            ("损坏.docx", b"not a docx", "INGEST_PARSE_FAILED"),
            ("损坏.pdf", b"not a pdf", "INGEST_PARSE_FAILED"),
            ("损坏.pptx", b"not a pptx", "INGEST_PARSE_FAILED"),
        ]:
            file_id = upload_file(app, filename, content)
            result = invoke(app, "ingest_parse", file_id=file_id)
            assert not result.ok and result.error_code == code and result.error

    def test_settings(self, app):
        defaults = settings_reg.values()
        assert defaults["ingest.allowed_forms"] == "docx,pptx,pdf,md,txt"
        assert defaults["ingest.chunk_target_chars"] == 800
        assert defaults["ingest.chunk_max_chars"] == 1500
        for patch in [{"ingest.chunk_max_chars": 0}, {"ingest.chunk_target_chars": 1501},
                      {"ingest.allowed_forms": "txt,exe"}, {"ingest.allowed_forms": ", "}]:
            assert settings_reg.validate_patch(patch)[1]
        assert not settings_reg.apply_patch({"ingest.allowed_forms": "MD"})[1]
        file_id = upload_file(app, "笔记.txt", b"hello")
        result = invoke(app, "ingest_parse", file_id=file_id)
        assert result.error_code == "INGEST_UNSUPPORTED_FORM"
