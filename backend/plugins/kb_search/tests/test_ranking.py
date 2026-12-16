"""kb.search 纯逻辑单测：点积打分、阈值过滤、排序与条数上限。"""

import base64
import struct
import sys
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.kb_search.service.search import (  # noqa: E402
    _decode_vectors,
    cosine_scores,
    rank_hits,
)


def test_cosine_scores_skip_dimension_mismatch():
    entries = [
        {"item_id": "a", "vector": (1.0, 0.0)},
        {"item_id": "b", "vector": (0.0, 1.0)},
        {"item_id": "c", "vector": (1.0,)},
    ]
    scored = cosine_scores([0.6, 0.8], entries)
    scores = {entry["item_id"]: score for entry, score in scored}
    assert set(scores) == {"a", "b"}
    assert scores["a"] == pytest.approx(0.6)
    assert scores["b"] == pytest.approx(0.8)


def test_rank_hits_filters_by_min_score():
    scored = [
        ({"item_id": "a"}, 0.45),
        ({"item_id": "b"}, 0.44),
        ({"item_id": "c"}, 0.9),
    ]
    ranked = rank_hits(scored, 5, 0.45)
    assert [entry["item_id"] for entry, _ in ranked] == ["c", "a"]


def test_rank_hits_desc_and_top_k():
    scored = [
        ({"item_id": "a"}, 0.5),
        ({"item_id": "b"}, 0.9),
        ({"item_id": "c"}, 0.7),
    ]
    ranked = rank_hits(scored, 2, 0.0)
    assert [entry["item_id"] for entry, _ in ranked] == ["b", "c"]


def test_rank_hits_zero_top_k():
    scored = [({"item_id": "a"}, 0.9)]
    assert rank_hits(scored, 0, 0.0) == []


def test_decode_vectors_skips_invalid_dim():
    blob = base64.b64encode(struct.pack("<2f", 0.5, 0.5)).decode("ascii")
    items = [
        {
            "item_id": "a", "text": "t", "provenance": "m#page=1",
            "source_ref": "m", "source_type": "document",
            "vector_b64": blob, "dim": 2,
        },
        {
            "item_id": "b", "text": "t", "provenance": "m#page=2",
            "source_ref": "m", "source_type": "document",
            "vector_b64": blob, "dim": 3,
        },
    ]
    entries = _decode_vectors(items)
    assert len(entries) == 1
    assert entries[0]["item_id"] == "a"
    assert entries[0]["vector"] == pytest.approx((0.5, 0.5))
