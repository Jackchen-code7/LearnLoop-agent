"""E2 接口：分级指导 HTTP 接口（前缀 /api/plugins/tutor.guide）。

统一响应结构与 W1 一致：
    成功 {"success": true, "data": ...}
    失败 {"success": false, "error": "...", "code": "TUTOR_GUIDE_*"}（details 可选）
"""

from flask import Blueprint, jsonify, request

from core.host import resolve_tool

bp = Blueprint("tutor_guide_api", __name__, url_prefix="/api/plugins/tutor.guide")

_NOT_FOUND_CODES = {
    "TUTOR_GUIDE_ASSIGNMENT_NOT_FOUND",
    "TUTOR_GUIDE_STEP_NOT_FOUND",
}
_INPUT_CODES = {"TUTOR_GUIDE_BAD_LEVEL", "BAD_PARAMS"}
_CAPABILITY_CODES = {"TUTOR_GUIDE_LLM_FAILED", "NO_SUCH_TOOL"}


def _status_for(code: str) -> int:
    if code in _NOT_FOUND_CODES:
        return 404
    if code in _INPUT_CODES:
        return 400
    if code in _CAPABILITY_CODES:
        return 503
    return 500


def _ok(data, status: int = 200):
    return jsonify({"success": True, "data": data}), status


def _fail(code: str, error: str, status: int | None = None):
    return (
        jsonify({
            "success": False,
            "error": error or code or "处理失败",
            "code": code or "INTERNAL",
        }),
        status if status is not None else _status_for(code or "INTERNAL"),
    )


def _invoke(tool_name: str, **kwargs):
    tool = resolve_tool(tool_name)
    if tool is None:
        return None, ("NO_SUCH_TOOL", f"工具 {tool_name} 未注册（依赖插件未启用）")
    try:
        return tool.run(ctx=None, **kwargs), None
    except Exception as exc:  # noqa: BLE001
        return None, ("INTERNAL", f"{type(exc).__name__}: {exc}")


def _payload() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@bp.post("/assignments/<assignment_id>/level")
def set_level(assignment_id):
    payload = _payload()
    level = payload.get("level")
    reason = payload.get("reason", "")
    if reason is None:
        reason = ""
    if not isinstance(reason, str):
        return _fail("BAD_PARAMS", "reason 必须为字符串")
    result, err = _invoke(
        "tutor_guide_set_level",
        assignment_id=assignment_id,
        level=str(level or "").strip(),
        reason=reason,
    )
    if err:
        return _fail(*err)
    if not result.ok:
        return _fail(result.error_code, result.error)
    return _ok(result.data)


@bp.post("/assignments/<assignment_id>/guide")
def guide(assignment_id):
    payload = _payload()
    level = payload.get("level")
    raw_seq = payload.get("step_seq")
    step_seq = None
    if raw_seq is not None and str(raw_seq).strip() != "":
        if isinstance(raw_seq, bool):
            return _fail("BAD_PARAMS", "step_seq 必须为整数")
        try:
            step_seq = int(raw_seq)
        except (TypeError, ValueError):
            return _fail("BAD_PARAMS", "step_seq 必须为整数")
    result, err = _invoke(
        "tutor_guide",
        assignment_id=assignment_id,
        level=str(level or "").strip(),
        step_seq=step_seq,
    )
    if err:
        return _fail(*err)
    if not result.ok:
        return _fail(result.error_code, result.error)
    return _ok(result.data)


@bp.get("/assignments/<assignment_id>/levels")
def levels(assignment_id):
    result, err = _invoke("tutor_guide_level_logs", assignment_id=assignment_id)
    if err:
        return _fail(*err)
    if not result.ok:
        return _fail(result.error_code, result.error)
    return _ok(result.data)
