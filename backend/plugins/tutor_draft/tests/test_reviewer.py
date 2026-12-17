"""tutor.draft 纯检查逻辑单测（不依赖数据库与模型）。"""

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[3]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from plugins.tutor_draft.service.reviewer import check_draft

_STEP = {
    "id": "s1",
    "seq": 1,
    "action": "解释牛顿第二定律",
    "deliverable": "一段完整的书面解释",
    "knowledge_points": [{"item_id": "k1", "provenance": "mat#page=1", "score": 0.9}],
    "covered": True,
}


def test_result_keys_only_problems_and_questions():
    result = check_draft(_STEP, "牛顿第二定律说明物体加速度与合外力成正比、与质量成反比。")
    assert set(result.keys()) == {"problems", "questions"}
    assert isinstance(result["problems"], list)
    assert isinstance(result["questions"], list)
    assert result["questions"]


def test_short_or_irrelevant_draft_gets_problems():
    result = check_draft(_STEP, "不知道")
    joined = " ".join(result["problems"])
    assert "过短" in joined
    assert "未体现步骤要求" in joined
    assert set(result.keys()) == {"problems", "questions"}


def test_no_knowledge_points_asks_about_basis():
    step = {**_STEP, "knowledge_points": [], "covered": False}
    result = check_draft(step, "牛顿第二定律说明加速度与合外力成正比，并与质量成反比，公式为F=ma。")
    assert any("知识库中暂无覆盖" in q for q in result["questions"])
    assert "problems" in result and "questions" in result
