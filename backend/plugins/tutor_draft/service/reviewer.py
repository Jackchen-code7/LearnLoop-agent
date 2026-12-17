"""草稿确定性检查：只产出 problems 与 questions，不产出任何改写结果（不调用模型）。"""

import re

_BODY_MIN = 10
_DELIVERABLE_MIN = 20


def _short(text, limit: int = 40) -> str:
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)] + "…"


def _keywords(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z0-9]{2,}", str(text or ""))
    for run in re.findall(r"[\u4e00-\u9fff]{2,}", str(text or "")):
        words.extend(run[i : i + 2] for i in range(len(run) - 1))
    return list(dict.fromkeys(words))


def check_draft(step: dict, body: str) -> dict:
    """对草稿做问题检查；返回结构固定为 {problems, questions}（不含改写字段）。"""
    text = " ".join(str(body or "").split())
    action = str((step or {}).get("action") or "").strip()
    deliverable = str((step or {}).get("deliverable") or "").strip()
    points = (step or {}).get("knowledge_points") or []
    web_sources = [w for w in ((step or {}).get("web_sources") or []) if isinstance(w, dict)]

    problems: list[str] = []
    if not text:
        problems.append("草稿内容为空，请先写出你的作答。")
    else:
        if len(text) < _BODY_MIN:
            problems.append("草稿内容过短，可能没有完整回答本步骤的要求。")
        if action:
            keywords = _keywords(action)
            if keywords and not any(k in text for k in keywords):
                problems.append(f"草稿未体现步骤要求「{_short(action)}」的关键内容。")
        if deliverable and len(text) < _DELIVERABLE_MIN:
            problems.append(f"草稿尚未清楚说明本步骤产出物「{_short(deliverable)}」。")

    questions: list[str] = []
    if action:
        questions.append(f"你是否完整回答了步骤要求「{_short(action)}」？")
    if points:
        questions.append("你的作答是否说明了所依据的知识点出处？")
    elif web_sources:
        questions.append("本步骤关联的是联网搜索参考（未写入知识库知识点），你是否核对了来源链接？")
    else:
        questions.append("本步骤在知识库中暂无覆盖，你能否补充自己的依据或向老师确认？")
    questions.append("请自查：你的结论、推导过程与最终表述是否一致？")

    return {"problems": problems, "questions": questions}
