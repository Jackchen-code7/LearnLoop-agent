"""W1 真实向量模型 smoke（slow）：用本机 BGE-small-zh ONNX 模型跑通真实编码链路。

跳过条件：未设置环境变量 KB_TEST_MODEL_DIR，或该目录下缺少 onnx/model.onnx / tokenizer.json。
"""

import os
from pathlib import Path

import pytest

from core.registry import settings as settings_reg
from core.registry import tools as tool_reg

MODEL_DIR = os.environ.get("KB_TEST_MODEL_DIR", "").strip()


def _run(name: str, **kwargs):
    tool = tool_reg.resolve_tool(name)
    assert tool is not None, name
    return tool.run(ctx=None, **kwargs)


@pytest.mark.slow
def test_real_onnx_model_ingest_and_search(app):
    if not MODEL_DIR:
        pytest.skip("未设置环境变量 KB_TEST_MODEL_DIR，跳过真实模型 smoke")
    if not Path(MODEL_DIR, "onnx", "model.onnx").exists() or not Path(MODEL_DIR, "tokenizer.json").exists():
        pytest.skip(f"本机没有可用的本地向量模型目录：{MODEL_DIR}")

    with app.app_context():
        _snapshot, problems, _notes = settings_reg.apply_patch({
            "kb.embedding_dir": MODEL_DIR,
            "kb.min_score": 0.35,
        })
        assert problems == [], problems

        chunks = [
            {"text": "苹果是一种常见的水果，富含多种维生素。", "provenance": "real-1#page=1"},
            {"text": "香蕉是黄色的水果，热量较高。", "provenance": "real-1#page=2"},
            {"text": "量子力学研究微观粒子的运动规律。", "provenance": "real-1#page=3"},
        ]
        res = _run(
            "kb_ingest_chunks", material_ref="real-1",
            source_type="document", chunks=chunks,
        )
        assert res.ok, res.to_dict()
        assert res.data["indexed"] == 3
        assert res.data["skipped"] == 0

        found = _run("kb_search", query="苹果是什么水果")
        assert found.ok, found.to_dict()
        hits = found.data["hits"]
        assert hits, "真实模型应至少命中一条"
        assert "苹果" in hits[0]["text"]
        assert hits[0]["provenance"] == "real-1#page=1"
        assert hits[0]["score"] >= 0.35

        stats = _run("kb_store_stats")
        assert stats.ok
        assert stats.data["items"] == 3
        assert stats.data["embeddings"] == 3
        assert stats.data["dim"] == 512

        # 重复提交幂等（不重复编码、不重复入库）
        again = _run(
            "kb_ingest_chunks", material_ref="real-1",
            source_type="document", chunks=chunks,
        )
        assert again.ok and again.data["indexed"] == 0 and again.data["skipped"] == 3

        # force=true 全量重编码
        full = _run("kb_reindex", force=True)
        assert full.ok, full.to_dict()
        assert full.data == {"indexed": 3, "dim": 512}
