"""W1 知识库契约测试（对应 工作包/w1_kb/CONTRACT.md）。

覆盖：
- 5 个插件加载、组 kb 入口与依赖闭包、设置组 kb、错误码目录、两张表；
- 对外工具 kb_ingest_chunks / kb_search / kb_ask / kb_reindex 的契约字段与错误码；
- 6 个 HTTP 接口（统一响应结构、状态映射）；
- 验收标准：写入 3 条后能检索；模型未配置时健康项不可用且工具返回可读错误；
  索引可从向量表重建（重启模拟）；无覆盖不调用模型；有覆盖时 citations 必须来自本次检索。

向量编码器使用确定性桩（不加载真实 ONNX 模型）；真实模型由 slow 演示/手工验证。
"""

import importlib
import json
import math
import os
import sys

import pytest

from core.errors import known_codes
from core.registry import settings as settings_reg
from core.registry import tools as tool_reg

_LEXICON = ("苹果", "香蕉", "量子", "物理")
_DIM = len(_LEXICON)


def _plugin_module(tool_name: str, suffix: str):
    """按工具类所在模块定位同插件里的子模块（插件包名带路径哈希，不可硬编码）。"""
    tool = tool_reg.resolve_tool(tool_name)
    assert tool is not None, f"工具 {tool_name} 未注册"
    tools_module = sys.modules[tool.__class__.__module__]
    package = tools_module.__package__
    return importlib.import_module(f"{package}.{suffix}")


def _run(tool_name: str, **kwargs):
    tool = tool_reg.resolve_tool(tool_name)
    assert tool is not None, f"工具 {tool_name} 未注册"
    return tool.run(ctx=None, **kwargs)


def _vec(text: str) -> list:
    values = [1.0 if word in text else 0.0 for word in _LEXICON]
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


def _fake_encode_documents(texts):
    return [_vec(str(t)) for t in texts], _DIM, "fake-model"


def _fake_encode_query(text):
    return _vec(str(text)), _DIM, "fake-model"


@pytest.fixture()
def stub_encoder(app, monkeypatch):
    """把 kb.embed 的编码器替换为确定性桩；模型可用性检查也通过。"""
    enc = _plugin_module("kb_ingest_chunks", "service.encoder")
    monkeypatch.setattr(enc, "encode_documents", _fake_encode_documents)
    monkeypatch.setattr(enc, "encode_query", _fake_encode_query)
    monkeypatch.setattr(enc, "encoder_dim", lambda: _DIM)
    monkeypatch.setattr(enc, "current_model_label", lambda: "fake-model")
    monkeypatch.setattr(enc, "check_model_ready", lambda: (True, "桩模型就绪"))
    return enc


@pytest.fixture()
def qa_module(app):
    return _plugin_module("kb_ask", "service.qa")


_CHUNKS = [
    {"text": "苹果是一种常见的水果，富含维生素。", "provenance": "mat-001#page=1"},
    {"text": "香蕉是黄色的水果，热量较高。", "provenance": "mat-001#page=2"},
    {"text": "量子力学研究微观粒子的运动规律。", "provenance": "mat-001#page=3"},
]


def _ingest(app, chunks=None, material_ref="mat-001", source_type="document"):
    with app.app_context():
        return _run(
            "kb_ingest_chunks",
            material_ref=material_ref,
            source_type=source_type,
            chunks=chunks if chunks is not None else _CHUNKS,
        )


def _search(app, query, **kwargs):
    with app.app_context():
        return _run("kb_search", query=query, **kwargs)


def _llm_response(content: str):
    class _Message:
        pass

    msg = _Message()
    msg.content = content
    return {"message": msg, "prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}


# ---------------------------------------------------------------------------
# 1. 平台装配与契约登记
# ---------------------------------------------------------------------------
def test_kb_plugins_loaded_and_contract_registered(app, client):
    from core import loader

    report = loader.last()
    by_id = {r.id: r for r in report.plugins}
    for pid in ("kb.store", "kb.embed", "kb.search", "kb.qa", "kb.entry"):
        assert by_id[pid].state == "enabled", (pid, by_id[pid].reason)
        assert by_id[pid].manifest.group == "kb"
    assert by_id["kb.entry"].manifest.frontend_entry is True
    assert tuple(by_id["kb.entry"].manifest.requires) == ("kb.qa", "kb.store")

    # 对外工具与归属
    expected_owners = {
        "kb_ingest_chunks": "kb.embed",
        "kb_reindex": "kb.embed",
        "kb_search": "kb.search",
        "kb_ask": "kb.qa",
        "kb_lookup_items": "kb.store",
    }
    for name, owner in expected_owners.items():
        assert tool_reg.resolve_tool(name) is not None, name
        assert tool_reg.registry().owner_of(name) == owner, name

    # 设置组 kb 由 kb.embed 声明
    groups = {g["key"]: g for g in settings_reg.groups()}
    assert "kb" in groups
    assert groups["kb"]["owner"] == "kb.embed"
    rules = settings_reg.field_rules()
    assert set(rules) >= {
        "kb.top_k", "kb.min_score", "kb.embedding_dir",
        "kb.embedding_max_length", "kb.query_instruction",
    }

    # 错误码目录（契约第六节）
    codes = known_codes()
    for code in (
        "KB_STORE_NOT_FOUND", "KB_STORE_DB_FAILED", "KB_STORE_BAD_PARAMS",
        "KB_EMBED_EMPTY_CHUNKS", "KB_EMBED_BAD_PROVENANCE", "KB_EMBED_FAILED",
        "KB_SEARCH_EMPTY_QUERY", "KB_SEARCH_INDEX_EMPTY", "KB_SEARCH_EMBED_FAILED",
        "KB_QA_EMPTY_QUESTION", "KB_QA_LLM_FAILED", "KB_QA_COVERAGE_NONE",
        "KB_ENTRY_BAD_PARAMS",
    ):
        assert code in codes, code

    # 两张表
    with app.app_context():
        from infra import db as infra_db

        tables = infra_db.table_names()
    assert "plg_kb_store_item" in tables
    assert "plg_kb_store_embedding" in tables

    # 组视图：组 kb 唯一入口为 kb.entry
    payload = client.get("/api/platform/plugins").get_json()
    assert payload["success"] is True
    kb_group = next((g for g in payload["data"]["groups"] if g["key"] == "kb"), None)
    assert kb_group is not None
    assert kb_group["entry"] == "kb.entry"
    assert {m["id"] for m in kb_group["members"]} == {
        "kb.store", "kb.embed", "kb.search", "kb.qa", "kb.entry"
    }

    # 健康项：5 个插件各自登记，且默认（模型目录为空）向量模型项报不可用
    health = client.get("/api/health").get_json()
    items = health["checks"]["plugin_items"]
    for name in ("kb_store", "kb_embed_model", "kb_search_index", "kb_qa_llm", "kb_entry_api"):
        assert name in items, name
    assert items["kb_embed_model"]["ok"] is False
    assert "kb.embedding_dir" in items["kb_embed_model"]["detail"]


# ---------------------------------------------------------------------------
# 2. 写入 → 检索 → 幂等与阈值
# ---------------------------------------------------------------------------
def test_ingest_then_search_and_idempotency(app, stub_encoder):
    res = _ingest(app)
    assert res.ok, res.to_dict()
    assert res.data["indexed"] == 3
    assert len(res.data["item_ids"]) == 3
    assert res.data["skipped"] == 0

    # 幂等：同一 provenance 重复提交不重复入库
    again = _ingest(app)
    assert again.ok
    assert again.data["indexed"] == 0
    assert again.data["item_ids"] == []
    assert again.data["skipped"] == 3

    found = _search(app, "苹果")
    assert found.ok, found.to_dict()
    hits = found.data["hits"]
    assert hits, "应命中苹果条目"
    assert "苹果" in hits[0]["text"]
    assert hits[0]["provenance"] == "mat-001#page=1"
    assert hits[0]["source_ref"] == "mat-001"
    assert hits[0]["source_type"] == "document"
    assert hits[0]["score"] >= 0.45
    assert set(hits[0]) == {
        "item_id", "text", "provenance", "score", "source_ref", "source_type"
    }
    scores = [h["score"] for h in hits]
    assert scores == sorted(scores, reverse=True)

    # top_k
    top1 = _search(app, "苹果 香蕉", top_k=1)
    assert top1.ok and len(top1.data["hits"]) == 1

    # 阈值过滤：不相关查询返回空 hits（成功，不是错误）
    none = _search(app, "火星")
    assert none.ok and none.data["hits"] == []

    with app.app_context():
        stats = _run("kb_store_stats")
    assert stats.ok
    assert stats.data["items"] == 3
    assert stats.data["embeddings"] == 3
    assert stats.data["dim"] == _DIM
    assert stats.data["last_indexed_at"]


# ---------------------------------------------------------------------------
# 3. 输入校验与错误码
# ---------------------------------------------------------------------------
def test_ingest_input_errors_and_provenance_formats(app, stub_encoder):
    cases = [
        ({"material_ref": "mat-001", "source_type": "document", "chunks": []},
         "KB_EMBED_EMPTY_CHUNKS"),
        ({"material_ref": "mat-001", "source_type": "document",
          "chunks": [{"text": "  ", "provenance": "mat-001#page=1"}]},
         "KB_EMBED_EMPTY_CHUNKS"),
        ({"material_ref": "mat-001", "source_type": "document",
          "chunks": [{"text": "苹果", "provenance": "mat-001#bad"}]},
         "KB_EMBED_BAD_PROVENANCE"),
        ({"material_ref": "mat-001", "source_type": "document",
          "chunks": [{"text": "苹果", "provenance": "other#page=1"}]},
         "KB_EMBED_BAD_PROVENANCE"),
        ({"material_ref": "v-1", "source_type": "video",
          "chunks": [{"text": "视频内容", "provenance": "v-1#page=1"}]},
         "KB_EMBED_BAD_PROVENANCE"),
    ]
    with app.app_context():
        for kwargs, code in cases:
            res = _run("kb_ingest_chunks", **kwargs)
            assert not res.ok, kwargs
            assert res.error_code == code, (kwargs, res.to_dict())
        res = _run("kb_search", query="   ")
        assert not res.ok and res.error_code == "KB_SEARCH_EMPTY_QUERY"

    # video / other 的合法 provenance
    video = _ingest(
        app, material_ref="v-1", source_type="video",
        chunks=[{"text": "苹果 视频内容", "provenance": "v-1#t=10-20"}],
    )
    assert video.ok and video.data["indexed"] == 1
    other = _ingest(
        app, material_ref="o-1", source_type="other",
        chunks=[{"text": "香蕉 笔记", "provenance": "o-1#chunk=3"}],
    )
    assert other.ok and other.data["indexed"] == 1


# ---------------------------------------------------------------------------
# 4. 模型未配置：健康项不可用、工具返回可读错误（不崩溃）
# ---------------------------------------------------------------------------
def test_model_not_configured_degrades_readably(app, client):
    with app.app_context():
        searched = _run("kb_search", query="苹果")
        assert not searched.ok
        assert searched.error_code == "KB_SEARCH_EMBED_FAILED"
        assert "embedding_dir" in searched.error

        ingested = _run(
            "kb_ingest_chunks", material_ref="mat-001",
            source_type="document", chunks=_CHUNKS,
        )
        assert not ingested.ok
        assert ingested.error_code == "KB_EMBED_FAILED"

        reindexed = _run("kb_reindex", force=True)
        assert not reindexed.ok
        assert reindexed.error_code == "KB_EMBED_FAILED"

        # kb_lookup_items 是纯只读查询，不依赖向量模型：模型未配置也必须可用
        looked = _run("kb_lookup_items", source_ref="mat-001")
        assert looked.ok, looked.to_dict()
        assert looked.data["items"] == []

    health = client.get("/api/health").get_json()
    model_item = health["checks"]["plugin_items"]["kb_embed_model"]
    assert model_item["ok"] is False
    assert "embedding_dir" in model_item["detail"]

    # HTTP 检索同样给出可读错误（capability → 503）
    resp = client.post("/api/plugins/kb.entry/search", json={"query": "苹果"})
    assert resp.status_code == 503
    payload = resp.get_json()
    assert payload["success"] is False
    assert payload["code"] == "KB_SEARCH_EMBED_FAILED"


def test_kb_settings_check_and_on_change(app):
    settings_mod = _plugin_module("kb_ingest_chunks", "settings")
    results = settings_mod.SETTINGS.check()
    by_name = {item["name"]: item for item in results}
    assert "向量模型" in by_name
    assert by_name["向量模型"]["ok"] is False   # 默认 embedding_dir 为空
    notes = settings_mod.SETTINGS.on_change({"kb.top_k": 6})
    assert notes and any("检索参数" in n for n in notes)
    notes2 = settings_mod.SETTINGS.on_change({"kb.embedding_dir": "/tmp/x"})
    assert notes2 and any("kb_reindex" in n for n in notes2)


# ---------------------------------------------------------------------------
# 5. kb_ask：无覆盖不调用模型
# ---------------------------------------------------------------------------
def test_ask_no_coverage_does_not_call_llm(app, stub_encoder, qa_module, monkeypatch):
    calls: list = []
    monkeypatch.setattr(qa_module, "llm_available", lambda: True)

    def _forbidden(messages, **kwargs):
        calls.append(messages)
        return _llm_response("{}")

    monkeypatch.setattr(qa_module, "llm_chat", _forbidden)

    with app.app_context():
        res = _run("kb_ask", question="苹果是什么？")
        assert res.ok, res.to_dict()
        assert res.data["covered"] is False
        assert "知识库暂无覆盖" in res.data["answer"]
        assert res.data["citations"] == []
        assert res.data["reason"]
        assert calls == []

    # 写入后问一个不相关的词：仍不应调用模型
    assert _ingest(app).ok
    with app.app_context():
        res2 = _run("kb_ask", question="火星的天气如何？")
        assert res2.ok and res2.data["covered"] is False
        assert "知识库暂无覆盖" in res2.data["answer"]
        assert res2.data["citations"] == []
        assert calls == []

        empty = _run("kb_ask", question=" ")
        assert not empty.ok and empty.error_code == "KB_QA_EMPTY_QUESTION"


# ---------------------------------------------------------------------------
# 6. kb_ask：有覆盖时引用必须来自本次检索；无效引用不编造
# ---------------------------------------------------------------------------
def test_ask_with_coverage_and_citation_validation(app, stub_encoder, qa_module, monkeypatch):
    assert _ingest(app).ok
    monkeypatch.setattr(qa_module, "llm_available", lambda: True)
    calls: list = []

    def _valid_llm(messages, **kwargs):
        calls.append(messages)
        content = json.dumps(
            {"answer": "苹果是一种水果[1]。", "citations": [1], "sufficient": True},
            ensure_ascii=False,
        )
        return _llm_response(content)

    monkeypatch.setattr(qa_module, "llm_chat", _valid_llm)

    with app.app_context():
        res = _run("kb_ask", question="苹果是什么？")
        assert res.ok, res.to_dict()
        assert res.data["covered"] is True
        assert res.data["answer"].startswith("苹果是一种水果")
        cites = res.data["citations"]
        assert len(cites) == 1
        assert cites[0]["provenance"] == "mat-001#page=1"
        searched = _run("kb_search", query="苹果是什么？")
        hit_ids = {h["item_id"] for h in searched.data["hits"]}
        assert cites[0]["item_id"] in hit_ids
        assert len(calls) == 1
        joined = " ".join(str(m.get("content", "")) for m in calls[0])
        assert "[1]" in joined and "mat-001#page=1" in joined

    # 越界编号 / 不存在的 item_id → 丢弃，不编造引用
    def _invalid_llm(messages, **kwargs):
        content = json.dumps(
            {"answer": "苹果是水果[9]。", "citations": [9, "not-an-id"], "sufficient": True},
            ensure_ascii=False,
        )
        return _llm_response(content)

    monkeypatch.setattr(qa_module, "llm_chat", _invalid_llm)
    with app.app_context():
        bad = _run("kb_ask", question="苹果是什么？")
        assert bad.ok
        assert bad.data["covered"] is False
        assert bad.data["citations"] == []

    # 模型声明资料不足 → covered=false、无引用
    def _insufficient_llm(messages, **kwargs):
        content = json.dumps(
            {"answer": "知识库暂无覆盖", "citations": [], "sufficient": False},
            ensure_ascii=False,
        )
        return _llm_response(content)

    monkeypatch.setattr(qa_module, "llm_chat", _insufficient_llm)
    with app.app_context():
        ins = _run("kb_ask", question="苹果是什么？")
        assert ins.ok and ins.data["covered"] is False and ins.data["citations"] == []

    # 模型返回纯文本且无引用标记 → 不编造引用
    monkeypatch.setattr(qa_module, "llm_chat", lambda messages, **kw: _llm_response("苹果是水果。"))
    with app.app_context():
        plain = _run("kb_ask", question="苹果是什么？")
        assert plain.ok
        assert plain.data["covered"] is False
        assert plain.data["citations"] == []


# ---------------------------------------------------------------------------
# 7. 重建索引：增量 / 全量
# ---------------------------------------------------------------------------
def test_reindex_incremental_and_force(app, stub_encoder):
    assert _ingest(app).ok
    with app.app_context():
        inc = _run("kb_reindex", force=False)
        assert inc.ok and inc.data == {"indexed": 0, "dim": _DIM}
        full = _run("kb_reindex", force=True)
        assert full.ok and full.data == {"indexed": 3, "dim": _DIM}

        # 删掉一条向量：force=false 只补齐缺失的那一条
        models_mod = _plugin_module("kb_store_write_items", "models")
        from core.host import db

        row = db.session.query(models_mod.KbEmbedding).first()
        assert row is not None
        db.session.delete(row)
        db.session.commit()

        inc2 = _run("kb_reindex", force=False)
        assert inc2.ok and inc2.data == {"indexed": 1, "dim": _DIM}
        stats = _run("kb_store_stats")
        assert stats.data["embeddings"] == 3


# ---------------------------------------------------------------------------
# 8. 重启后索引可从向量表重建
# ---------------------------------------------------------------------------
def test_index_rebuilt_from_table_after_restart(app, stub_encoder, monkeypatch):
    assert _ingest(app).ok
    data_path = os.environ["MKAP_DATA_DIR"]
    plugins_root = os.environ["MKAP_PLUGINS_DIR"]

    from core.registry import reset_all

    reset_all()
    monkeypatch.setenv("MKAP_DATA_DIR", data_path)
    monkeypatch.setenv("MKAP_PLUGINS_DIR", plugins_root)

    from app import create_app

    restarted = create_app(start_runner=False)
    restarted.config.update(TESTING=True)
    try:
        with restarted.app_context():
            res = _run("kb_search", query="苹果")
            assert res.ok, res.to_dict()
            assert res.data["hits"], "重启后应能从 plg_kb_store_embedding 重建索引并命中"
            assert res.data["hits"][0]["provenance"] == "mat-001#page=1"
    finally:
        from core.registry import reset_all as _reset

        _reset()


# ---------------------------------------------------------------------------
# 9. HTTP 接口（6 条路由 + 统一响应 + 状态映射）
# ---------------------------------------------------------------------------
def test_http_endpoints(app, client, stub_encoder, qa_module, monkeypatch):
    assert _ingest(app).ok

    # GET /items
    resp = client.get("/api/plugins/kb.entry/items")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["success"] is True
    data = payload["data"]
    assert data["total"] == 3 and len(data["items"]) == 3
    assert data["limit"] == 20 and data["offset"] == 0
    first = data["items"][0]
    assert set(first) == {
        "id", "text", "provenance", "source_ref", "source_type", "created_at"
    }

    resp = client.get(
        "/api/plugins/kb.entry/items",
        query_string={"source_type": "document", "source_ref": "mat-001", "limit": 2, "offset": 1},
    )
    assert resp.status_code == 200
    d = resp.get_json()["data"]
    assert d["total"] == 3 and len(d["items"]) == 2
    assert d["limit"] == 2 and d["offset"] == 1

    for bad in ({"limit": "abc"}, {"limit": "0"}, {"offset": "-1"}, {"source_type": "unknown"}):
        r = client.get("/api/plugins/kb.entry/items", query_string=bad)
        assert r.status_code == 400, bad
        assert r.get_json()["code"] == "KB_ENTRY_BAD_PARAMS"

    # GET /items/<item_id>
    item_id = first["id"]
    r = client.get(f"/api/plugins/kb.entry/items/{item_id}")
    assert r.status_code == 200 and r.get_json()["data"]["id"] == item_id
    r = client.get("/api/plugins/kb.entry/items/nope")
    assert r.status_code == 404
    assert r.get_json()["code"] == "KB_STORE_NOT_FOUND"

    # POST /search
    r = client.post("/api/plugins/kb.entry/search", json={"query": "苹果"})
    assert r.status_code == 200
    hits = r.get_json()["data"]["hits"]
    assert hits and "苹果" in hits[0]["text"]
    r = client.post("/api/plugins/kb.entry/search", json={"query": ""})
    assert r.status_code == 400 and r.get_json()["code"] == "KB_SEARCH_EMPTY_QUERY"

    # POST /ask
    monkeypatch.setattr(qa_module, "llm_available", lambda: True)
    monkeypatch.setattr(
        qa_module, "llm_chat",
        lambda messages, **kw: _llm_response(json.dumps(
            {"answer": "苹果是一种水果[1]。", "citations": [1], "sufficient": True},
            ensure_ascii=False,
        )),
    )
    r = client.post("/api/plugins/kb.entry/ask", json={"question": "苹果是什么？"})
    assert r.status_code == 200
    d = r.get_json()["data"]
    assert d["covered"] is True and d["citations"]
    r = client.post("/api/plugins/kb.entry/ask", json={"question": ""})
    assert r.status_code == 400 and r.get_json()["code"] == "KB_QA_EMPTY_QUESTION"

    # GET /stats
    r = client.get("/api/plugins/kb.entry/stats")
    assert r.status_code == 200
    d = r.get_json()["data"]
    assert d["items"] == 3 and d["embeddings"] == 3 and d["dim"] == _DIM
    assert d["last_indexed_at"]

    # POST /reindex
    r = client.post("/api/plugins/kb.entry/reindex", json={"force": True})
    assert r.status_code == 200
    assert r.get_json()["data"] == {"indexed": 3, "dim": _DIM}
    r = client.post("/api/plugins/kb.entry/reindex", json={"force": "yes"})
    assert r.status_code == 400 and r.get_json()["code"] == "KB_ENTRY_BAD_PARAMS"


# ---------------------------------------------------------------------------
# 10. 回归：外键开启的连接上，写入必须按“条目 → 向量”的顺序 INSERT
# ---------------------------------------------------------------------------
def test_foreign_keys_on_and_parent_inserted_before_child(app, stub_encoder):
    """两张表只有外键列、没有 relationship()，SQLAlchemy 不会按外键推断 INSERT 顺序。

    回归场景：worker 线程拿到的是新建的、PRAGMA foreign_keys=ON 的连接；
    如果先 INSERT plg_kb_store_embedding 再 INSERT plg_kb_store_item，
    真实任务里会直接外键失败。主线程第一条连接也必须启用外键。
    """
    import threading

    from core.host import db
    from sqlalchemy import event, text

    with app.app_context():
        # 主线程第一条连接（create_all 建立的那条）也必须外键检查开启
        assert int(db.session.execute(text("PRAGMA foreign_keys")).scalar() or 0) == 1
        engine = db.engine

    statements: list = []

    def _capture(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001
        low = statement.lower().strip()
        if low.startswith("insert into plg_kb_store"):
            statements.append(low)

    event.listen(engine, "before_cursor_execute", _capture)
    result: dict = {}
    errors: list = []

    def worker() -> None:
        try:
            with app.app_context():
                result["fk"] = int(db.session.execute(text("PRAGMA foreign_keys")).scalar() or 0)
                result["res"] = _run(
                    "kb_ingest_chunks", material_ref="mat-thread",
                    source_type="document",
                    chunks=[{"text": "苹果 线程写入", "provenance": "mat-thread#page=1"}],
                )
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    try:
        thread = threading.Thread(target=worker, name="kb-worker-test")
        thread.start()
        thread.join(timeout=30)
        assert not thread.is_alive(), "worker 线程写入超时"
    finally:
        event.remove(engine, "before_cursor_execute", _capture)

    assert not errors, f"{type(errors[0]).__name__}: {errors[0]}"
    assert result.get("fk") == 1, "worker 线程的新连接应启用外键检查"
    res = result["res"]
    assert res.ok, res.to_dict()
    assert res.data["indexed"] == 1
    assert len(statements) == 2, statements
    item_pos = next(i for i, s in enumerate(statements) if "plg_kb_store_item" in s)
    emb_pos = next(i for i, s in enumerate(statements) if "plg_kb_store_embedding" in s)
    assert item_pos < emb_pos, f"INSERT 顺序错误：{statements}"


# ---------------------------------------------------------------------------
# 11. 联网来源（W4）写入约定：source_type=other + provenance=web-<hash>#url=<URL>
# ---------------------------------------------------------------------------
def test_web_source_ingest_idempotent_and_provenance_limit(app, stub_encoder):
    material_ref = "web-abc123def456"
    provenance = "web-abc123def456#url=https://example.com/article?a=1&b=2#sec"
    chunks = [{
        "text": "苹果是一种常见的水果（联网搜索摘要）。",
        "provenance": provenance,
    }]

    first = _ingest(app, material_ref=material_ref, source_type="other", chunks=chunks)
    assert first.ok, first.to_dict()
    assert first.data["indexed"] == 1
    assert first.data["skipped"] == 0
    assert len(first.data["item_ids"]) == 1
    item_id = first.data["item_ids"][0]

    # source_type 保持 other；source_ref 为 web-<hash>；provenance 原样保留 URL 的 ? & #
    with app.app_context():
        listed = _run("kb_store_list_items", source_ref=material_ref, source_type="other")
        assert listed.ok
        assert listed.data["total"] == 1
        item = listed.data["items"][0]
        assert item["id"] == item_id
        assert item["source_type"] == "other"
        assert item["source_ref"] == material_ref
        assert item["provenance"] == provenance

    # 幂等：同一 provenance 重复提交不重复入库，计入 skipped
    again = _ingest(app, material_ref=material_ref, source_type="other", chunks=chunks)
    assert again.ok
    assert again.data["indexed"] == 0
    assert again.data["item_ids"] == []
    assert again.data["skipped"] == 1

    # 检索命中带 source_type=other 与原样 provenance（前端据此展示「来源：联网搜索」+ URL）
    found = _search(app, "苹果")
    assert found.ok, found.to_dict()
    hit = next(h for h in found.data["hits"] if h["provenance"] == provenance)
    assert hit["source_type"] == "other"
    assert hit["source_ref"] == material_ref

    # 长度边界：provenance 恰好 512 字符通过；513 字符返回 KB_EMBED_BAD_PROVENANCE
    base = "web-len#url=https://example.com/"
    ok_provenance = base + "a" * (512 - len(base))
    assert len(ok_provenance) == 512
    ok_write = _ingest(
        app, material_ref="web-len", source_type="other",
        chunks=[{"text": "香蕉 长度边界", "provenance": ok_provenance}],
    )
    assert ok_write.ok, ok_write.to_dict()
    assert ok_write.data["indexed"] == 1

    too_long = base + "a" * (513 - len(base))
    assert len(too_long) == 513
    bad = _ingest(
        app, material_ref="web-len", source_type="other",
        chunks=[{"text": "苹果 超长", "provenance": too_long}],
    )
    assert not bad.ok
    assert bad.error_code == "KB_EMBED_BAD_PROVENANCE"


# ---------------------------------------------------------------------------
# 12. kb_lookup_items：按 provenance / source_ref 查询已有条目（W4 幂等复用）
# ---------------------------------------------------------------------------
def test_lookup_items_by_provenance_and_source_ref(app, stub_encoder):
    first = _ingest(app)   # 3 条：mat-001#page=1..3
    assert first.ok

    with app.app_context():
        listed = _run("kb_store_list_items", limit=10)
        assert listed.ok
    by_prov = {it["provenance"]: it["id"] for it in listed.data["items"]}
    assert set(by_prov) == {"mat-001#page=1", "mat-001#page=2", "mat-001#page=3"}

    # 按 provenance 批量：按输入顺序返回已命中的条目（未命中的不返回）
    with app.app_context():
        res = _run(
            "kb_lookup_items",
            provenances=["mat-001#page=3", "mat-001#page=1", "nope#page=9"],
        )
    assert res.ok, res.to_dict()
    items = res.data["items"]
    assert [it["provenance"] for it in items] == ["mat-001#page=3", "mat-001#page=1"]
    assert items[0]["item_id"] == by_prov["mat-001#page=3"]
    assert items[0]["source_ref"] == "mat-001"
    assert items[0]["source_type"] == "document"
    assert set(items[0]) == {"item_id", "provenance", "source_ref", "source_type"}

    # 按 source_ref 查询（3 条）；与 provenances 组合时取交集
    with app.app_context():
        by_ref = _run("kb_lookup_items", source_ref="mat-001")
        both = _run(
            "kb_lookup_items", source_ref="mat-001",
            provenances=["mat-001#page=2", "mat-001#page=9"],
        )
    assert by_ref.ok and len(by_ref.data["items"]) == 3
    assert both.ok
    assert [it["provenance"] for it in both.data["items"]] == ["mat-001#page=2"]

    # 未命中 → 成功且空数组；查询为只读（条目数不变）
    with app.app_context():
        empty = _run("kb_lookup_items", provenances=["nope#x=1"])
        stats = _run("kb_store_stats")
    assert empty.ok and empty.data["items"] == []
    assert stats.data["items"] == 3

    # 参数校验：无参数 / 空列表 / 非数组 / 非字符串项 / 超过 200 个 / 空 source_ref
    bad_cases = [
        {},
        {"provenances": []},
        {"provenances": "x"},
        {"provenances": [1]},
        {"provenances": [""]},
        {"provenances": [f"p#{i}" for i in range(201)]},
        {"source_ref": ""},
    ]
    with app.app_context():
        for kwargs in bad_cases:
            bad = _run("kb_lookup_items", **kwargs)
            assert not bad.ok, kwargs
            assert bad.error_code == "KB_STORE_BAD_PARAMS", (kwargs, bad.to_dict())

    # 幂等复用场景：新旧 provenance 混合写入后，用 lookup 找回所有条目的 item_id
    chunks_again = [
        {"text": "苹果 新条目", "provenance": "mat-001#page=4"},
        {"text": "苹果 旧条目", "provenance": "mat-001#page=1"},
    ]
    second = _ingest(app, chunks=chunks_again)
    assert second.ok
    assert second.data["indexed"] == 1 and second.data["skipped"] == 1
    with app.app_context():
        looked = _run(
            "kb_lookup_items",
            provenances=["mat-001#page=4", "mat-001#page=1"],
        )
    assert looked.ok
    ids = {it["provenance"]: it["item_id"] for it in looked.data["items"]}
    assert ids["mat-001#page=4"] == second.data["item_ids"][0]
    assert ids["mat-001#page=1"] == by_prov["mat-001#page=1"]
