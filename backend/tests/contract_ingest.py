"""W2 交接契约。可从 backend 执行 python -m pytest tests/contract_ingest.py。"""

import io
import json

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


class TestChunk:
    def test_with_and_without_parsed_input(self, app):
        file_id = upload_file(app, "讲义.md", "动物\n\n草原\n\n森林".encode())
        parsed = invoke(app, "ingest_parse", file_id=file_id)
        direct = invoke(app, "ingest_chunk", file_id=file_id, chunks=parsed.data["blocks"])
        automatic = invoke(app, "ingest_chunk", file_id=file_id)
        assert direct.ok and direct.data == automatic.data
        assert direct.data == {
            "count": 1,
            "chunks": [{"text": "动物\n\n草原\n\n森林", "provenance": f"{file_id}#para=1"}],
        }
        invalid = invoke(app, "ingest_chunk", file_id=file_id, chunks=[{"text": "没有位置"}])
        assert invalid.error_code == "INGEST_CHUNK_FAILED"
        empty = invoke(app, "ingest_chunk", file_id=file_id, chunks=[])
        assert empty.error_code == "INGEST_EMPTY_CONTENT"
        assert invoke(app, "ingest_chunk", file_id="missing").error_code == "INGEST_FILE_MISSING"

    def test_w1_keeps_long_page_continuations(self, app, monkeypatch):
        from .test_contract_kb import _fake_encode_documents, _plugin_module

        encoder = _plugin_module("kb_ingest_chunks", "service.encoder")
        monkeypatch.setattr(encoder, "encode_documents", _fake_encode_documents)
        patch = {"ingest.chunk_target_chars": 5, "ingest.chunk_max_chars": 5}
        assert not settings_reg.apply_patch(patch)[1]
        file_id = upload_file(app, "讲义.txt", b"test")
        blocks = [{"text": "苹果和香蕉都是水果。量子物理", "provenance": f"{file_id}#page=7"}]
        result = invoke(app, "ingest_chunk", file_id=file_id, chunks=blocks)
        assert result.ok and result.data["count"] == 3
        params = dict(material_ref=file_id, source_type="document", chunks=result.data["chunks"])
        first = invoke(app, "kb_ingest_chunks", **params)
        assert first.ok and first.data["indexed"] == 3
        again = invoke(app, "kb_ingest_chunks", **params)
        assert again.ok and again.data["indexed"] == 0 and again.data["skipped"] == 3


class TestDocumentTask:
    def test_task_center_reuses_file_and_w1(self, app, client, execute, monkeypatch):
        from .test_contract_kb import _fake_encode_documents, _plugin_module

        encoder = _plugin_module("kb_ingest_chunks", "service.encoder")
        monkeypatch.setattr(encoder, "encode_documents", _fake_encode_documents)
        file_id = upload_file(app, "食品.txt", "香蕉和苹果".encode())
        payload = {"type": "ingest_document", "params": {"file_id": file_id}}
        for attempt in range(2):
            task_id = client.post("/api/tasks", json=payload).get_json()["data"]["id"]
            assert execute(task_id)["state"] == "SUCCEEDED"
            task = client.get(f"/api/tasks/{task_id}").get_json()["data"]
            assert "1 个知识块" in task["result"]["summary"]
            turns = client.get(f"/api/tasks/{task_id}/turns").get_json()["data"]["items"]
            expected = ["ingest_parse", "ingest_chunk", "kb_ingest_chunks"] if attempt == 0 else []
            assert [turn["tool"] for turn in turns] == expected
            if turns:
                assert json.loads(turns[1]["input"]) == {"file_id": file_id}
        assert invoke(app, "kb_store_stats").data["items"] == 1


ROOT = "/api/plugins/ingest"


def submit(client, name, data):
    response = client.post(ROOT + "/upload", data={"file": (io.BytesIO(data), name)})
    assert response.status_code == 202, response.get_json()
    return response.get_json()["data"]


def detail(client, material_id):
    return client.get(f"{ROOT}/materials/{material_id}").get_json()["data"]


class TestMaterials:
    def test_upload_validation(self, app, client):
        for files, code in [
            ({}, "INGEST_FILE_MISSING"),
            ({"file": (io.BytesIO(b""), "empty.txt")}, "INGEST_EMPTY_CONTENT"),
            ({"file": (io.BytesIO(b"x"), "data.xlsx")}, "INGEST_UNSUPPORTED_FORM"),
        ]:
            response = client.post(ROOT + "/upload", data=files)
            assert response.status_code == 400
            assert response.get_json()["code"] == code
        assert client.get(ROOT + "/materials?limit=0").status_code == 400
        assert client.get(ROOT + "/materials").get_json()["data"]["total"] == 0

    def test_failed_file_and_deletion(self, client, execute):
        row = submit(client, "损坏.docx", b"broken")
        url = ROOT + "/materials/" + row["material_id"]
        assert client.delete(url).status_code == 409
        assert not execute(row["task_id"])["ok"]
        material = detail(client, row["material_id"])
        assert material["error_code"] == "INGEST_PARSE_FAILED" and material["reason"]
        assert material["state"] == "failed" and material["chunks"] == []
        assert client.delete(url).status_code == 200
        assert client.get(url).status_code == client.delete(url).status_code == 404

    def test_chunk_preview_and_retry_after_model_setup(self, app, client, execute, monkeypatch):
        from .test_contract_kb import _fake_encode_documents, _plugin_module

        row = submit(client, "实验记录.txt", "苹果富含维生素".encode())
        assert not execute(row["task_id"])["ok"]
        first = detail(client, row["material_id"])
        assert first["error_code"] == "KB_EMBED_FAILED" and "kb.embedding_dir" in first["reason"]
        assert first["chunks"][0]["text"] == "苹果富含维生素"
        assert first["chunks"][0]["location"] == {"unit": "para", "start": 1, "end": 1}
        encoder = _plugin_module("kb_ingest_chunks", "service.encoder")
        monkeypatch.setattr(encoder, "encode_documents", _fake_encode_documents)
        payload = {"type": "ingest_document", "params": {"file_id": row["file_id"]}}
        task_id = client.post("/api/tasks", json=payload).get_json()["data"]["id"]
        assert execute(task_id)["state"] == "SUCCEEDED"
        item = client.get(ROOT + "/materials").get_json()["data"]["items"][0]
        assert item["state"] == "indexed" and item["indexed_count"] == item["chunk_count"] == 1
        assert not item["reason"] and not item["error_code"] and item["task_id"] == task_id
        assert "chunks" not in item
        url = ROOT + "/materials/" + row["material_id"]
        assert client.delete(url).status_code == 200
        assert invoke(app, "kb_store_stats").data["items"] == 1
        assert client.get("/api/files/" + row["file_id"]).data == "苹果富含维生素".encode()
        from core.host import db
        with app.app_context():
            assert db.session.execute(db.text("SELECT count(*) FROM plg_ingest_chunk")).scalar() == 0


    def test_group_and_task_contract(self, client):
        from core.errors import known_codes
        from core.registry import tasks, tools

        groups = client.get("/api/platform/groups").get_json()["data"]["items"]
        group = next(g for g in groups if g["key"] == "ingest")
        assert group["entry"] == "ingest.entry" and group["state"] == "enabled"
        assert {p["id"] for p in group["members"]} == {"ingest.parse", "ingest.chunk", "ingest.entry"}
        assert tools.registry().owner_of("ingest_parse") == "ingest.parse"
        assert tools.registry().owner_of("ingest_chunk") == "ingest.chunk"
        task = tasks.registry().get("ingest_document")
        assert task.owner == "ingest.entry" and task.params_schema["required"] == ["file_id"]
        assert set(known_codes()) >= {
            "INGEST_FILE_MISSING", "INGEST_UNSUPPORTED_FORM", "INGEST_PARSE_FAILED",
            "INGEST_EMPTY_CONTENT", "INGEST_CHUNK_FAILED",
        }

    def test_abort_while_queued(self, client):
        row = submit(client, "未执行.txt", b"abort")
        response = client.post(f"/api/tasks/{row['task_id']}/abort")
        assert response.status_code == 200
        item = detail(client, row["material_id"])
        assert item["state"] == "failed" and item["error_code"] == "ABORTED"
        assert client.delete(ROOT + "/materials/" + row["material_id"]).status_code == 200

    def test_second_batch_failure_and_retry(self, app, client, execute, monkeypatch):
        from core.host import ToolResult
        from .test_contract_kb import _fake_encode_documents, _plugin_module

        encoder = _plugin_module("kb_ingest_chunks", "service.encoder")
        monkeypatch.setattr(encoder, "encode_documents", _fake_encode_documents)
        patch = {"ingest.chunk_target_chars": 1, "ingest.chunk_max_chars": 1}
        assert not settings_reg.apply_patch(patch)[1]
        original = resolve_tool("kb_ingest_chunks").run
        batches = []

        def fail_second_batch(ctx, **kwargs):
            batches.append(kwargs["chunks"])
            assert kwargs["source_type"] == "document"
            assert kwargs["material_ref"] == row["material_id"]
            if len(batches) == 2:
                return ToolResult.failure("KB_EMBED_FAILED", "测试中断")
            return original(ctx, **kwargs)

        monkeypatch.setattr(resolve_tool("kb_ingest_chunks"), "run", fail_second_batch)
        row = submit(client, "文稿.txt", b"x" * 35)
        assert not execute(row["task_id"])["ok"]
        item = detail(client, row["material_id"])
        assert item["reason"] == "测试中断"
        assert item["indexed_count"] == 32 and item["chunk_count"] == 35
        # 修改设置后重试仍沿用已存块，避免 W1 的出处判重丢掉续块。
        assert not settings_reg.apply_patch({"ingest.chunk_max_chars": 50})[1]
        payload = {"type": "ingest_document", "params": {"file_id": row["file_id"]}}
        retry = client.post("/api/tasks", json=payload).get_json()["data"]
        assert execute(retry["id"])["state"] == "SUCCEEDED"
        assert len(batches) == 3 and batches[1] == batches[2]
        assert invoke(app, "kb_store_stats").data["items"] == 35
        assert detail(client, row["material_id"])["indexed_count"] == 35

    @pytest.mark.slow
    def test_docx_to_real_kb(self, client, execute):
        import os

        docx = pytest.importorskip("docx")
        model_dir = os.environ.get("KB_TEST_MODEL_DIR")
        if not model_dir:
            pytest.skip("设置 KB_TEST_MODEL_DIR 后验证真实向量检索")
        assert not settings_reg.apply_patch({"kb.embedding_dir": model_dir})[1]
        doc = docx.Document()
        doc.add_heading("光合作用", level=1)
        doc.add_paragraph("绿色植物吸收光能，将水和二氧化碳转化为有机物并释放氧气。")
        data = io.BytesIO()
        doc.save(data)
        row = submit(client, "生物课件.docx", data.getvalue())
        assert execute(row["task_id"])["state"] == "SUCCEEDED"
        material = detail(client, row["material_id"])
        assert material["state"] == "indexed" and material["chunk_count"] == 1
        response = client.post("/api/plugins/kb.entry/search", json={"query": "光合作用释放什么气体"})
        hit = response.get_json()["data"]["hits"][0]
        assert "氧气" in hit["text"]
        assert hit["source_type"] == "document" and hit["source_ref"] == row["material_id"]
        assert hit["provenance"] == material["chunks"][0]["provenance"]


    def test_long_filename_and_queue_failure(self, client, monkeypatch):
        from infra.runner import runner

        def offline(_task_id):
            raise RuntimeError("queue offline")

        monkeypatch.setattr(runner, "submit", offline)
        name = "资料" * 70 + ".txt"
        response = client.post(ROOT + "/upload", data={"file": (io.BytesIO(b"text"), name)})
        assert response.status_code == 503
        assert response.get_json()["code"] == "EXEC_ERROR"
        item = client.get(ROOT + "/materials").get_json()["data"]["items"][0]
        assert len(item["title"]) <= 120 and len(item["title"].encode()) <= 255
        assert item["title"].startswith("资料") and item["form"] == "txt"
        assert item["state"] == "failed" and item["reason"]
        assert client.get("/api/files/" + item["file_id"]).data == b"text"

    def test_task_center_reports_missing_file(self, client, execute):
        job = {"type": "ingest_document", "params": {"file_id": "missing"}}
        task_id = client.post("/api/tasks", json=job).get_json()["data"]["id"]
        assert not execute(task_id)["ok"]
        task = client.get(f"/api/tasks/{task_id}").get_json()["data"]
        assert task["state"] == "FAILED" and "INGEST_FILE_MISSING" in task["result"]["summary"]
