"""tutor.guide 纯逻辑单测（不依赖数据库与真实模型）。"""

import sys
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.tutor_guide.service import guide_rules as guide_service
from plugins.tutor_guide.service.errors import TutorGuideError


def test_level_rules_and_l4_submittable():
    l1 = guide_service.level_rules("L1")
    assert "查看步骤拆解" in l1["allowed"]
    assert "提交草稿检查" in l1["forbidden"]
    l4 = guide_service.level_rules("L4")
    assert l4["submittable"] is False
    assert "直接提交该内容" in l4["forbidden"]


def test_ensure_l4_marker():
    assert guide_service.ensure_l4_marker("示范解答").startswith(guide_service.L4_MARKER)
    marked = guide_service.ensure_l4_marker("示范解答")
    assert guide_service.ensure_l4_marker(marked) == marked


def test_build_l1_content_uses_provenance_or_marks_missing():
    assignment = {"title": "物理作业", "parsed": {"items": ["解释牛顿第二定律"], "constraints": []}}
    steps = [
        {
            "seq": 1,
            "action": "解释牛顿第二定律",
            "deliverable": "一段书面解释",
            "knowledge_points": [{"item_id": "k1", "provenance": "mat#page=1", "score": 0.9}],
            "covered": True,
        },
        {
            "seq": 2,
            "action": "计算加速度",
            "deliverable": "计算过程",
            "knowledge_points": [],
            "covered": False,
        },
    ]
    text = guide_service.build_l1_content(assignment, steps)
    assert "mat#page=1" in text
    assert "知识库暂无覆盖" in text
    assert "模型" in text and "未调用模型" in text


def test_build_l1_content_without_steps_falls_back_to_items():
    assignment = {"title": "数学作业", "parsed": {"items": ["证明勾股定理"], "constraints": []}}
    text = guide_service.build_l1_content(assignment, [])
    assert "证明勾股定理" in text
    assert "知识库暂无覆盖" in text


def test_build_l1_content_shows_web_reference():
    assignment = {"title": "物理作业", "parsed": {"items": ["解释牛顿第二定律"], "constraints": []}}
    steps = [
        {
            "seq": 1,
            "action": "解释牛顿第二定律",
            "deliverable": "一段书面解释",
            "knowledge_points": [],
            "web_sources": [{"title": "牛顿定律", "url": "https://example.com/a"}],
            "covered": True,
        }
    ]
    text = guide_service.build_l1_content(assignment, steps)
    assert "联网参考：牛顿定律（https://example.com/a）" in text
    assert "知识库暂无覆盖" not in text


def test_bad_level_raises():
    with pytest.raises(TutorGuideError) as exc:
        guide_service.level_rules("L9")
    assert exc.value.code == "TUTOR_GUIDE_BAD_LEVEL"
