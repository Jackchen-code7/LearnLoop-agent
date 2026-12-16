"""平台自省接口：插件清单、扩展点目录、错误码目录、启停开关。

这些接口不服务任何业务功能，它们服务**协作与排障**：

  - `GET /api/platform/plugins`：谁被加载了、谁失败了、为什么
  - `GET /api/platform/contracts`：平台当前对外提供哪些扩展点（写公约时以它为准）
  - `GET /api/platform/errors`：错误码目录（前端文案、自检脚本都读它）
  - `POST /api/platform/plugins/<id>/disable|enable`：改配置，重启后生效

启停为什么不做热插拔：插件的模型、蓝图、设置都在启动时装配进注册表，
运行期卸载会留下一半残留（表还在、工具已消失）。"改配置 + 重启"语义清晰，
而且和"提交一次配置变更"在协作流程上是一致的。
"""

import logging

from flask import Blueprint, request

from api._common import fail, ok
from config.settings import load_settings, save_settings
from core import loader
from core import errors as core_errors
from core.contracts.manifest import EXTENSION_POINTS
from core.registry import blueprints as bp_reg
from core.registry import health as health_reg
from core.registry import settings as settings_reg
from core.registry import tasks as task_reg
from core.registry import tools as tool_reg

log = logging.getLogger(__name__)

bp = Blueprint("platform", __name__, url_prefix="/api/platform")


@bp.get("/plugins")
def list_plugins():
    """插件加载报告。失败原因逐条可见——这是排障的第一入口。"""
    report = loader.last()
    if report is None:
        return ok({"root": "", "summary": {}, "groups": [], "plugins": []})
    return ok(report.to_dict())


@bp.get("/groups")
def list_groups():
    """按插件组聚合的视图：组的入口插件、成员、整体状态。

    前端侧栏的导航入口按组生成，一组一个；设置页的插件清单按组展示。
    """
    report = loader.last()
    if report is None:
        return ok({"items": []})
    return ok({"items": report.group_view()})


@bp.get("/contracts")
def list_contracts():
    """扩展点目录：平台对插件承诺的接口全在这里。"""
    return ok({
        "extension_points": list(EXTENSION_POINTS),
        "tools": tool_reg.registry().catalog(),
        "task_types": task_reg.registry().catalog(),
        "blueprints": bp_reg.registry().catalog(),
        "settings_groups": settings_reg.groups(),
        "settings_fields": settings_reg.editable_fields(),
        "health_items": health_reg.registry().catalog(),
        "error_codes": len(core_errors.known_codes()),
    })


@bp.get("/errors")
def list_errors():
    """错误码目录。插件登记的错误码也在其中。"""
    items = [
        {
            "code": code,
            "category": info.category,
            "category_text": core_errors.CATEGORY_META[info.category]["text"],
            "retryable": core_errors.CATEGORY_META[info.category]["retryable"],
            "message": info.message,
        }
        for code, info in sorted(core_errors.known_codes().items())
    ]
    return ok({"items": items, "count": len(items)})


def _set_disabled(plugin_id: str, disabled: bool) -> tuple[dict, list[str]]:
    """改 plugins.disabled 列表。平台自有开关，不走用户设置白名单。"""
    settings = load_settings()
    node = settings.setdefault("plugins", {})
    current = list(node.get("disabled") or [])
    notes: list[str] = []

    if disabled and plugin_id not in current:
        current.append(plugin_id)
        notes.append(f"插件 {plugin_id} 已标记禁用，重启后端后生效")
    elif not disabled and plugin_id in current:
        current = [x for x in current if x != plugin_id]
        notes.append(f"插件 {plugin_id} 已标记启用，重启后端后生效")
    else:
        notes.append(f"插件 {plugin_id} 当前已是{'禁用' if disabled else '启用'}状态")

    node["disabled"] = current
    save_settings(settings)
    return settings, notes


@bp.post("/plugins/<plugin_id>/disable")
def disable_plugin(plugin_id: str):
    _, notes = _set_disabled(plugin_id, True)
    return ok({"disabled": (load_settings().get("plugins") or {}).get("disabled", []), "notes": notes})


@bp.post("/plugins/<plugin_id>/enable")
def enable_plugin(plugin_id: str):
    _, notes = _set_disabled(plugin_id, False)
    return ok({"disabled": (load_settings().get("plugins") or {}).get("disabled", []), "notes": notes})


@bp.get("/summary")
def summary():
    """一屏总览：版本、插件计数、注册表规模。首页与自检脚本用。"""
    from config import constants

    report = loader.last()
    return ok({
        "platform": constants.PLATFORM_NAME,
        "version": constants.VERSION,
        "plugins": report.summary() if report else {},
        "groups": len(report.group_view()) if report else 0,
        "tools": len(tool_reg.registry().names()),
        "task_types": len(task_reg.registry().codes()),
        "settings_groups": len(settings_reg.groups()),
        "blueprints": len(bp_reg.registry().all()),
        "health_items": len(health_reg.registry().all()),
        "error_codes": len(core_errors.known_codes()),
    })
