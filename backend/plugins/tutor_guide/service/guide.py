"""分级指导领域逻辑：L1 确定性拼装（不调用模型），L2–L4 走平台模型网关。"""

import json

from core.host import llm_available, llm_chat, resolve_tool

from . import store
from .errors import TutorGuideError

from .guide_rules import (
    L4_MARKER,
    LEVEL_RULES,
    _short,
    build_l1_content,
    ensure_l4_marker,
    level_rules,
)

_LEVEL_INSTRUCTIONS = {
    "L2": "只给启发式提示和引导性问题，帮助学生自己思考，不要直接给出完整解答。",
    "L3": "给出详细的分步指导（每步做什么、检查点、易错点），不要给可直接提交的完整答案。",
    "L4": "给出完整的示范解答（模型生成的示范内容，不可直接提交）。",
}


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
                    "web_sources": [
                        {
                            "title": w.get("title") or "",
                            "url": w.get("url") or "",
                            "snippet": w.get("snippet") or w.get("summary") or "",
                        }
                        for w in (s.get("web_sources") or [])
                        if isinstance(w, dict)
                    ],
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
                    "你是作业辅导助手。不得编造知识库出处；知识点没有覆盖时明确说明「知识库暂无覆盖」。"
                    "若步骤带 web_sources，可将其作为联网参考并注明来源 URL，但不得伪造链接。\n"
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
