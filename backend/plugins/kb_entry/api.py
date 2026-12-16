"""E2 接口：知识库 HTTP 接口（W1 契约第四节）。

前缀 `/api/plugins/kb.entry`，统一响应结构：
    成功 {"success": true, "data": ...}
    失败 {"success": false, "error": "...", "code": "KB_*"}（details 可选）

每个路由只做参数校验 → 调对应工具（resolve_tool）→ 包装结果；
业务逻辑全部在工具及其所属插件里。
"""

from flask import Blueprint, jsonify, request

from core.host import resolve_tool

bp = Blueprint("kb_entry_api", __name__, url_prefix="/api/plugins/kb.entry")

_INPUT_CODES = {
    "KB_SEARCH_EMPTY_QUERY",
    "KB_EMBED_EMPTY_CHUNKS",
    "KB_EMBED_BAD_PROVENANCE",
    "KB_QA_EMPTY_QUESTION",
    "KB_ENTRY_BAD_PARAMS",
    "BAD_PARAMS",
}
_CAPABILITY_CODES = {
    "KB_SEARCH_INDEX_EMPTY",
    "KB_SEARCH_EMBED_FAILED",
    "KB_EMBED_FAILED",
    "KB_QA_LLM_FAILED",
    "KB_QA_COVERAGE_NONE",
}
_SOURCE_TYPES = ("document", "video", "other")


def _status_for(code: str) -> int:
    if code == "KB_STORE_NOT_FOUND":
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
    """调用已注册工具；返回 (result, (code, error))。"""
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


def _int_arg(name: str, default: int):
    raw = request.args.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return None


@bp.get("/items")
def list_items():
    limit = _int_arg("limit", 20)
    offset = _int_arg("offset", 0)
    if limit is None or offset is None:
        return _fail("KB_ENTRY_BAD_PARAMS", "limit / offset 必须为整数")
    if limit < 1 or limit > 100 or offset < 0:
        return _fail("KB_ENTRY_BAD_PARAMS", "limit 须在 1–100，offset 须 ≥ 0")
    source_ref = (request.args.get("source_ref") or "").strip() or None
    source_type = (request.args.get("source_type") or "").strip() or None
    if source_type and source_type not in _SOURCE_TYPES:
        return _fail("KB_ENTRY_BAD_PARAMS", "source_type 必须为 document / video / other")
    result, err = _invoke(
        "kb_store_list_items",
        source_ref=source_ref, source_type=source_type,
        limit=limit, offset=offset,
    )
    if err:
        return _fail(*err)
    if not result.ok:
        return _fail(result.error_code, result.error)
    return _ok(result.data)


@bp.get("/items/<item_id>")
def get_item(item_id):
    result, err = _invoke("kb_store_get_item", item_id=item_id)
    if err:
        return _fail(*err)
    if not result.ok:
        return _fail(result.error_code, result.error)
    return _ok(result.data)


@bp.post("/search")
def search():
    payload = _payload()
    query = payload.get("query")
    if not isinstance(query, str) or not query.strip():
        return _fail("KB_SEARCH_EMPTY_QUERY", "检索问题不能为空")
    top_k = payload.get("top_k")
    if top_k is not None:
        if isinstance(top_k, bool):
            return _fail("KB_ENTRY_BAD_PARAMS", "top_k 必须为整数")
        try:
            top_k = int(top_k)
        except (TypeError, ValueError):
            return _fail("KB_ENTRY_BAD_PARAMS", "top_k 必须为整数")
    result, err = _invoke("kb_search", query=query.strip(), top_k=top_k)
    if err:
        return _fail(*err)
    if not result.ok:
        return _fail(result.error_code, result.error)
    return _ok(result.data)


@bp.post("/ask")
def ask():
    payload = _payload()
    question = payload.get("question")
    if not isinstance(question, str) or not question.strip():
        return _fail("KB_QA_EMPTY_QUESTION", "问题不能为空")
    result, err = _invoke("kb_ask", question=question.strip())
    if err:
        return _fail(*err)
    if not result.ok:
        return _fail(result.error_code, result.error)
    return _ok(result.data)


@bp.post("/reindex")
def reindex():
    payload = _payload()
    force = payload.get("force", False)
    if not isinstance(force, bool):
        return _fail("KB_ENTRY_BAD_PARAMS", "force 必须为布尔值")
    result, err = _invoke("kb_reindex", force=force)
    if err:
        return _fail(*err)
    if not result.ok:
        return _fail(result.error_code, result.error)
    return _ok(result.data)


@bp.get("/stats")
def stats():
    result, err = _invoke("kb_store_stats")
    if err:
        return _fail(*err)
    if not result.ok:
        return _fail(result.error_code, result.error)
    return _ok(result.data)
