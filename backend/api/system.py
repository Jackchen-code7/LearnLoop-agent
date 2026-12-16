"""系统支撑接口：健康检查、元数据。

响应结构约定：
  - /api/health 返回**裸对象**——它同时服务监控探针与人工检查；
  - 其余业务接口统一走 {success, data} 外层结构。

健康检查的两个来源：
  1. 平台自身（数据库、模型网关配置）
  2. **插件贡献的健康项**（插件经 E9 扩展点注册）
这样"哪个插件现在不能用"在同一个地方可见，而不是各自造状态接口。
"""

from flask import Blueprint, jsonify

from api._common import ok
from config import constants, secrets
from core import loader
from core.registry import health as health_reg
from core.registry import tasks as task_reg
from core.registry import tools as tool_reg
from infra import db as infra_db

bp = Blueprint("system", __name__, url_prefix="/api")


@bp.get("/health")
def health():
    """健康检查：能连库、能看到表、插件加载结果、插件自检。"""
    tables: list[str] = []
    db_ok = False
    try:
        tables = infra_db.table_names()
        db_ok = len(tables) > 0
    except Exception:  # noqa: BLE001
        db_ok = False

    report = loader.last()
    plugin_summary = report.summary() if report else {}

    payload = {
        "status": "ok" if db_ok else "degraded",
        "service": constants.PLATFORM_CODE,
        "version": constants.VERSION,
        "checks": {
            "database": {
                "ok": db_ok,
                "table_count": len(tables),
                "tables": tables,
            },
            "plugins": {
                "ok": not plugin_summary.get("failed"),
                "summary": plugin_summary,
                "root": report.root if report else "",
            },
            "cloud": {
                # 只报"是否已配置"，绝不回传密钥本体
                "configured": secrets.configured(),
            },
        },
    }
    # 插件贡献的健康项：单独一组，与平台检查并列
    plugin_checks = health_reg.registry().run_all()
    if plugin_checks:
        payload["checks"]["plugin_items"] = plugin_checks

    return jsonify(payload), (200 if db_ok else 503)


@bp.get("/meta/states")
def meta_states():
    """任务状态元数据。前端唯一来源，禁止前端硬编码。"""
    return ok({
        "states": constants.TASK_STATE_META,
        "transitions": {k: sorted(v) for k, v in constants.TASK_TRANSITIONS.items()},
    })


@bp.get("/meta/task-types")
def meta_task_types():
    """已注册的任务类型（前端下拉与参数表单的来源）。"""
    return ok({"items": task_reg.registry().catalog()})


@bp.get("/meta/tools")
def meta_tools():
    """已注册的工具（前端工具卡片、文档生成、自检都用它）。"""
    return ok({"items": tool_reg.registry().catalog()})
