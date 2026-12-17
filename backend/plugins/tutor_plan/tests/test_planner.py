"""tutor.plan 纯规划逻辑单测（不依赖数据库与真实检索）。"""

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.tutor_plan.service import rules as planner


def test_select_actions_respects_max_steps():
    assignment = {
        "parsed": {"items": ["步骤一", "步骤二", "步骤三"], "constraints": []},
        "title": "作业",
    }
    assert planner.select_actions(assignment, 2) == ["步骤一", "步骤二"]
    assert planner.select_actions(assignment, 10) == ["步骤一", "步骤二", "步骤三"]


def test_select_actions_falls_back_to_constraints_then_title():
    assert planner.select_actions({"parsed": {"items": [], "constraints": ["约束A"]}}, 5) == ["约束A"]
    assert planner.select_actions({"parsed": {}, "title": "标题"}, 5) == ["标题"]
    assert planner.select_actions({}, 5) == ["完成作业要求"]


def test_normalize_hits_filters_and_sorts():
    hits = [
        {"item_id": "b", "provenance": "m#para=2", "score": 0.5, "text": "x"},
        {"item_id": "a", "provenance": "m#page=1", "score": 0.9},
        {"item_id": "", "provenance": "m#page=2", "score": 0.8},
        {"item_id": "c", "provenance": "", "score": 0.8},
        "bad",
    ]
    points = planner.normalize_hits(hits)
    assert [p["item_id"] for p in points] == ["a", "b"]
    assert points[0] == {"item_id": "a", "provenance": "m#page=1", "score": 0.9}
    assert planner.normalize_hits(None) == []


def test_normalize_hits_keeps_optional_source_fields():
    hits = [
        {
            "item_id": "k1",
            "provenance": "web-abc#url=https://example.com/a",
            "score": 0.8,
            "source_type": "other",
            "source_ref": "web-abc",
        }
    ]
    assert planner.normalize_hits(hits) == [
        {
            "item_id": "k1",
            "provenance": "web-abc#url=https://example.com/a",
            "score": 0.8,
            "source_type": "other",
            "source_ref": "web-abc",
        }
    ]


def test_web_provenance_stable_and_correct():
    ref1, prov1 = planner.web_provenance("https://example.com/a")
    ref2, prov2 = planner.web_provenance("https://example.com/a")
    ref3, prov3 = planner.web_provenance("https://example.com/b")
    assert ref1 == ref2 and prov1 == prov2
    assert ref1.startswith("web-") and len(ref1) == 20
    assert prov1 == f"{ref1}#url=https://example.com/a"
    assert ref3 != ref1 and prov3 != prov1


def test_normalize_web_results_filters_and_dedups():
    results = [
        {"title": "A", "url": "https://a.example", "snippet": "sa"},
        {"title": "A2", "url": "https://a.example", "snippet": "dup"},
        {"title": "", "url": "http://b.example", "summary": "sb"},
        {"title": "bad", "url": "javascript:alert(1)"},
        {"title": "ftp", "url": "ftp://c.example"},
    ]
    out = planner.normalize_web_results(results, 5)
    assert [r["url"] for r in out] == ["https://a.example", "http://b.example"]
    assert out[0]["title"] == "A"
    assert out[1]["title"] == "http://b.example"
    assert len(planner.normalize_web_results(results, 1)) == 1
