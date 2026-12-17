"""分级指导领域逻辑：L1 确定性拼装（不调用模型），L2–L4 走平台模型网关。"""

import json

from core.host import llm_available, llm_chat, resolve_tool

from . import store
from .errors import TutorGuideError

L4_MARKER = "AI 生成，不可提交"

LEVEL_RULES = {
    "L1": {
        "allowed": ("查看步骤拆解", "查看知识点出处"),
        "forbidden": ("查看示范解答", "提交草稿检查"),
        "submittable": True,
    },
    "L2": {
        "allowed": ("查看启发式提示", "查看知识点出处"),
        "forbidden": ("查看完整解答", "提交草稿检查"),
        "submittable": True,
    },
    "L3": {
        "allowed": ("查看详细分步指导", "提交草稿检查"),
        "forbidden": ("查看完整示范解答",),
        "submittable": True,
    },
    "L4": {
        "allowed": ("查看完整示范解答", "提交草稿检查"),
        "forbidden": ("直接提交该内容",),
        "submittable": False,
    },
}

_LEVEL_INSTRUCTIONS = {
    "L2": "只给启发式提示和引导性问题，帮助学生自己思考，不要直接给出完整解答。",
    "L3": "给出详细的分步指导（每步做什么、检查点、易错点），不要给可直接提交的完整答案。",
    "L4": "给出完整的示范解答（模型生成的示范内容，不可直接提交）。",
}


def level_rules(level: str) -> dict:
    rules = LEVEL_RULES.get(str(level or ""))
    if rules is None:
        raise TutorGuideError("TUTOR_GUIDE_BAD_LEVEL", f"帮助级别不合法：{level}")
    return {
        "allowed": list(rules["allowed"]),
        "forbidden": list(rules["forbidden"]),
        "submittable": bool(rules["submittable"]),
    }


def ensure_l4_marker(content: str) -> str:
    """L4 正文由系统强制加标注；模型内容已带时不重复加。"""
    text = str(content or "").strip()
    if text.startswith(L4_MARKER):
        return text
    if not text:
        return L4_MARKER
    return f"{L4_MARKER}\n\n{text}"


def _short(text, limit: int = 80) -> str:
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)] + "…"


def build_l1_content(assignment: dict, steps: list, step_seq=None) -> str:
    """L1 确定性拼装：仅给步骤拆解、产出物与知识点出处，不调用模型。"""
    title = str((assignment or {}).get("title") or "作业").strip()
    parsed = (assignment or {}).get("parsed") or {}
    lines = [f"作业：{title}", "L1 提示（确定性拼装，未调用模型）："]

    chosen = []
    if step_seq is not None:
        try:
            seq_int = int(step_seq)
        except (TypeError, ValueError):
            seq_int = None
        chosen = [s for s in (steps or []) if int(s.get("seq") or 0) == seq_int]
    elif steps:
        chosen = list(steps)

    if not chosen:
        items = [str(x).strip() for x in (parsed.get("items") or []) if str(x).strip()]
        if not items:
            items = ["按作业要求完成作答"]
        for idx, item in enumerate(items, start=1):
            lines.append(f"步骤 {idx}：{item}")
            lines.append("  知识点：知识库暂无覆盖")
        return "\n".join(lines)

    for step in chosen:
        lines.append(f"步骤 {step.get('seq')}：{step.get('action')}")
        deliverable = str(step.get("deliverable") or "").strip()
        if deliverable:
            lines.append(f"  产出物：{deliverable}")
        points = step.get("knowledge_points") or []
        if points:
            for point in points:
                if not isinstance(point, dict):
                    continue
                lines.append(
                    f"  知识点：{point.get('item_id')}（出处：{point.get('provenance')}，"
                    f"相关度 {point.get('score')}）"
                )
        else:
            lines.append("  知识点：知识库暂无覆盖")
    return "\n".join(lines)


def _run_tool(name: str, **kwargs):
    tool = resolve_tool(name)
    if tool is None:
        return None, f"工具 {name} 未注册（依赖插件未启用）"
    try:
        return tool.run(ctx=None, **kwargs), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _get_assignment(assignment_id: str) -> dict:
    aid = str(assignment_id or "").strip()
    result, err = _run_tool("tutor_parse_get_assignment", assignment_id=aid)
    if err:
        raise TutorGuideError("TUTOR_GUIDE_ASSIGNMENT_NOT_FOUND", err)
    if result is None or not result.ok:
        code = getattr(result, "error_code", "") if result is not None else ""
        msg = getattr(result, "error", "") if result is not None else ""
        if code in ("", "TUTOR_PARSE_ASSIGNMENT_NOT_FOUND", "NO_SUCH_TOOL"):
            raise TutorGuideError("TUTOR_GUIDE_ASSIGNMENT_NOT_FOUND", msg or f"作业 {aid} 不存在")
        raise TutorGuideError("TUTOR_GUIDE_DB_FAILED", f"{code}: {msg}".strip(": "))
    return result.data or {}


def _get_steps(assignment_id: str) -> list:
    result, err = _run_tool("tutor_plan_get_steps", assignment_id=assignment_id)
    if err:
        raise TutorGuideError("TUTOR_GUIDE_DB_FAILED", err)
    if result is None or not result.ok:
        code = getattr(result, "error_code", "") if result is not None else ""
        msg = getattr(result, "error", "") if result is not None else ""
        raise TutorGuideError("TUTOR_GUIDE_DB_FAILED", f"{code}: {msg}".strip(": "))
    data = result.data or {}
    steps = data.get("steps") if isinstance(data, dict) else []
    return steps if isinstance(steps, list) else []


def _get_step(assignment_id: str, seq):
    try:
        seq_int = int(seq)
    except (TypeError, ValueError):
        raise TutorGuideError("TUTOR_GUIDE_STEP_NOT_FOUND", f"步骤序号非法：{seq}")
    result, err = _run_tool("tutor_plan_get_step", assignment_id=assignment_id, seq=seq_int)
    if err:
        raise TutorGuideError("TUTOR_GUIDE_STEP_NOT_FOUND", err)
    if result is None or not result.ok:
        code = getattr(result, "error_code", "") if result is not None else ""
        msg = getattr(result, "error", "") if result is not None else ""
        if code == "TUTOR_PLAN_DB_FAILED":
            raise TutorGuideError("TUTOR_GUIDE_DB_FAILED", f"{code}: {msg}".strip(": "))
        raise TutorGuideError("TUTOR_GUIDE_STEP_NOT_FOUND", msg or f"步骤 {seq_int} 不存在")
    return result.data or {}


def _call_llm(messages: list) -> str:
    try:
        if not llm_available():
            raise TutorGuideError("TUTOR_GUIDE_LLM_FAILED", "未配置模型密钥（MKAP_LLM_API_KEY）")
        resp = llm_chat(messages, temperature=0.2, max_tokens=1500)
    except TutorGuideError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise TutorGuideError(
            "TUTOR_GUIDE_LLM_FAILED", f"{type(exc).__name__}: {exc}"
        ) from exc
    message = (resp or {}).get("message")
    content = getattr(message, "content", "") if message is not None else ""
    if not isinstance(content, str) or not content.strip():
        raise TutorGuideError("TUTOR_GUIDE_LLM_FAILED", "模型返回空内容")
    return content.strip()


def guide(assignment_id: str, level: str, step_seq=None) -> dict:
    lvl = str(level or "").strip()
    rules = level_rules(lvl)
    assignment = _get_assignment(assignment_id)
    aid = str(assignment.get("id") or assignment_id)
    steps = _get_steps(aid)
    step = _get_step(aid, step_seq) if step_seq is not None else None

    if lvl == "L1":
        content = build_l1_content(assignment, steps, step_seq=step_seq)
    else:
        selected_steps = [step] if step is not None else steps
        context = {
            "assignment": {
                "title": assignment.get("title") or "",
                "parsed": assignment.get("parsed") or {},
            },
            "steps": [
                {
                    "seq": s.get("seq"),
                    "action": s.get("action"),
                    "deliverable": s.get("deliverable"),
                    "knowledge_points": s.get("knowledge_points") or [],
                    "covered": bool(s.get("covered")),
                }
                for s in selected_steps
                if isinstance(s, dict)
            ],
        }
        if step_seq is not None and not context["steps"]:
            context["steps"] = [step]
        messages = [
            {
                "role": "system",
                "content": (
                    "你是作业辅导助手。不得编造知识库出处；知识点没有覆盖时明确说明「知识库暂无覆盖」。\n"
                    + _LEVEL_INSTRUCTIONS[lvl]
                ),
            },
            {
                "role": "user",
                "content": f"请根据以下作业信息给出 {lvl} 级别的指导：\n"
                + json.dumps(context, ensure_ascii=False),
            },
        ]
        content = _call_llm(messages)
        if lvl == "L4":
            content = ensure_l4_marker(content)

    return {
        "level": lvl,
        "content": content,
        "allowed": rules["allowed"],
        "forbidden": rules["forbidden"],
        "submittable": rules["submittable"],
    }


def set_level(assignment_id: str, level: str, reason: str = "") -> dict:
    lvl = str(level or "").strip()
    if lvl not in LEVEL_RULES:
        raise TutorGuideError("TUTOR_GUIDE_BAD_LEVEL", f"帮助级别不合法：{level}")
    aid = str(assignment_id or "").strip()
    result, err = _run_tool("tutor_parse_set_level", assignment_id=aid, level=lvl)
    if err:
        raise TutorGuideError("TUTOR_GUIDE_ASSIGNMENT_NOT_FOUND", err)
    if result is None or not result.ok:
        code = getattr(result, "error_code", "") if result is not None else ""
        msg = getattr(result, "error", "") if result is not None else ""
        if code == "TUTOR_PARSE_ASSIGNMENT_NOT_FOUND":
            raise TutorGuideError("TUTOR_GUIDE_ASSIGNMENT_NOT_FOUND", msg or f"作业 {aid} 不存在")
        if code == "TUTOR_PARSE_BAD_INPUT":
            raise TutorGuideError("TUTOR_GUIDE_BAD_LEVEL", msg or f"帮助级别不合法：{level}")
        raise TutorGuideError("TUTOR_GUIDE_DB_FAILED", f"{code}: {msg}".strip(": "))
    data = result.data or {}
    from_level = str(data.get("from_level") or "")
    changed_at = str(data.get("changed_at") or "")
    logged = False
    if from_level != lvl:
        log = store.log_level_change(aid, from_level, lvl, str(reason or ""))
        logged = True
        changed_at = log.get("changed_at") or changed_at
    return {
        "assignment_id": aid,
        "level": lvl,
        "from_level": from_level,
        "changed_at": changed_at,
        "logged": logged,
    }


def list_level_logs(assignment_id: str) -> dict:
    aid = str(assignment_id or "").strip()
    _get_assignment(aid)
    return {"logs": store.level_logs(aid)}
