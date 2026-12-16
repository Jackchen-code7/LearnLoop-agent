"""E2 接口扩展点：一个只属于本插件的接口。

路径必须落在 `/api/plugins/<插件 id>` 下——平台的 `/api` 命名空间不对插件开放，
否则插件之间抢路径的冲突会变成很难查的"某个接口偶尔 404"。
"""

from flask import Blueprint, request

from core.host import get_setting, resolve_tool

bp = Blueprint("demo_hello_api", __name__, url_prefix="/api/plugins/demo.hello")


@bp.get("/ping")
def ping():
    """最简单的连通性探针：证明插件蓝图确实被注册上了。"""
    return {
        "ok": True,
        "plugin": "demo.hello",
        "message": "pong",
        "tools": ["demo_echo"],
    }


@bp.post("/echo")
def echo():
    """不经 Agent、直接调工具的示例。

    生产代码不建议采用该方式（会绕过轨迹与预算）；此接口用于在**不启动模型**的
    前提下验证工具逻辑，属调试用途。
    """
    payload = request.get_json(silent=True) or {}
    text = str(payload.get("text") or "").strip()
    if not text:
        return {"ok": False, "code": "DEMO_HELLO_EMPTY", "error": "text 不能为空"}, 400

    tool = resolve_tool("demo_echo")
    if tool is None:
        return {"ok": False, "code": "NO_SUCH_TOOL", "error": "demo_echo 未注册"}, 500

    result = tool.run(ctx=None, text=text)
    return {
        "ok": result.ok,
        "data": result.data,
        "error_code": result.error_code,
        "summary": result.summary,
        "plugin_setting_preview": get_setting("demo.echo_text", "(未启用 demo.settings)"),
    }
