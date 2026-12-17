"""tutor.plan 纯规划逻辑单测（不依赖数据库与真实检索）。"""

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.tutor_plan.service import planner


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
