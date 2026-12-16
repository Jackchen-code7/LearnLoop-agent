"""设置接口：读取、写入、连通性校验。

三条约束在接口层落实：

1. **密钥永不回传**：只返回"是否已配置"的布尔值；
2. **写入前校验**：校验不通过整体拒绝，并逐项返回原因（不是一句"参数错误"）；
3. **Agent 不可达**：这些接口只服务前端，工具注册表里没有配置类工具。

字段清单、分组、默认值全部来自 core.registry.settings（插件声明制），
本文件**不含任何字段名**——这就是"插件设置集成到平台设置页"的落地方式。
"""

import logging

from flask import Blueprint, jsonify, request

from api._common import fail, ok
from core.registry import settings as settings_reg

log = logging.getLogger(__name__)

bp = Blueprint("settings_api", __name__, url_prefix="/api")


@bp.get("/settings")
def get_settings():
    return ok(settings_reg.snapshot())


@bp.put("/settings")
def put_settings():
    payload = request.get_json(silent=True) or {}
    patch = payload.get("values") if isinstance(payload.get("values"), dict) else payload
    if not isinstance(patch, dict) or not patch:
        return fail("没有要修改的配置项", "BAD_PARAMS")

    data, problems, _notes = settings_reg.apply_patch(patch)
    if problems:
        # 逐项返回原因：用户要能照着改，而不是猜
        return jsonify({
            "success": False,
            "error": f"{len(problems)} 项配置校验未通过",
            "code": "CONFIG_INVALID",
            "details": problems,
        }), 400

    return ok(data)


@bp.post("/settings/check")
def check_settings():
    """连通性校验：真实发请求，不是看配置项非空。"""
    payload = request.get_json(silent=True) or {}
    verify_llm = payload.get("verify_llm")
    try:
        report = settings_reg.check_connectivity(
            verify_llm=True if verify_llm is None else bool(verify_llm),
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("连通性校验失败")
        return fail(f"校验执行失败：{exc}", "INTERNAL", 500)
    return ok(report)
