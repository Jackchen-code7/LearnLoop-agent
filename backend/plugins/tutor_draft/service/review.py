"""草稿检查编排：级别校验 → 步骤校验 → 问题检查 → 追加记录 → 弱项上报。"""

from core.host import get_logger, resolve_tool

from . import store
from .errors import TutorDraftError
from .reviewer import check_draft

logger = get_logger("plugin.tutor_draft")

_ALLOWED_LEVELS = ("L3", "L4")


def _call_tool(name: str, **kwargs):
    tool = resolve_tool(name)
    if tool is None:
        return None, f"工具 {name} 未注册（依赖插件未启用）"
    try:
        return tool.run(ctx=None, **kwargs), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _get_assignment(assignment_id: str) -> dict:
    aid = str(assignment_id or "").strip()
    result, err = _call_tool("tutor_parse_get_assignment", assignment_id=aid)
    if err:
        raise TutorDraftError("TUTOR_DRAFT_ASSIGNMENT_NOT_FOUND", err)
    if result is None or not result.ok:
        code = getattr(result, "error_code", "") if result is not None else ""
        msg = getattr(result, "error", "") if result is not None else ""
        if code in ("", "TUTOR_PARSE_ASSIGNMENT_NOT_FOUND", "NO_SUCH_TOOL"):
            raise TutorDraftError(
                "TUTOR_DRAFT_ASSIGNMENT_NOT_FOUND", msg or f"作业 {aid} 不存在"
            )
        raise TutorDraftError("TUTOR_DRAFT_DB_FAILED", f"{code}: {msg}".strip(": "))
    return result.data or {}


def _get_step(assignment_id: str, seq) -> dict:
    try:
        seq_int = int(seq)
    except (TypeError, ValueError):
        raise TutorDraftError("TUTOR_DRAFT_STEP_NOT_FOUND", f"步骤序号非法：{seq}")
    result, err = _call_tool("tutor_plan_get_step", assignment_id=assignment_id, seq=seq_int)
    if err:
        raise TutorDraftError("TUTOR_DRAFT_STEP_NOT_FOUND", err)
    if result is None or not result.ok:
        code = getattr(result, "error_code", "") if result is not None else ""
        msg = getattr(result, "error", "") if result is not None else ""
        if code == "TUTOR_PLAN_DB_FAILED":
            raise TutorDraftError("TUTOR_DRAFT_DB_FAILED", f"{code}: {msg}".strip(": "))
        raise TutorDraftError(
            "TUTOR_DRAFT_STEP_NOT_FOUND", msg or f"步骤 {seq_int} 不存在"
        )
    return result.data or {}


def review_draft(assignment_id: str, step_seq, body) -> dict:
    """L3+ 草稿检查；返回只含 problems 与 questions。"""
    aid = str(assignment_id or "").strip()
    assignment = _get_assignment(aid)
    level = str(assignment.get("assist_level") or "L1").strip()
    if level not in _ALLOWED_LEVELS:
        raise TutorDraftError(
            "TUTOR_DRAFT_LEVEL_TOO_LOW",
            f"当前帮助级别为 {level}，草稿检查需要 L3 及以上",
        )
    step = _get_step(aid, step_seq)
    text = "" if body is None else str(body).strip()
    if not text:
        raise TutorDraftError("TUTOR_DRAFT_EMPTY_BODY", "草稿内容不能为空")
    feedback = check_draft(step, text)
    store.append_record(aid, step, text, feedback)

    # 弱项上报（tutor.guide）——尽力而为，失败不影响本次检查结果
    record_tool = resolve_tool("tutor_guide_record_weakpoint")
    if record_tool is not None:
        for problem in feedback.get("problems") or []:
            try:
                record_tool.run(
                    ctx=None,
                    assignment_id=aid,
                    topic=str(problem),
                    severity=0.8,
                    ref=f"{aid}#step={step.get('seq')}",
                    source="homework",
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("弱项上报失败：%s: %s", type(exc).__name__, exc)
    return {
        "problems": list(feedback.get("problems") or []),
        "questions": list(feedback.get("questions") or []),
    }
