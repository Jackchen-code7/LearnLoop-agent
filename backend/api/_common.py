"""接口响应统一结构。

成功与失败使用同一外层结构，失败必须携带可读说明与错误码。
前端只需一个 request() 封装即可统一处理，不需要逐接口特判。
"""

from flask import jsonify


def ok(data=None, status: int = 200, **extra):
    payload = {"success": True, "data": data}
    payload.update(extra)
    return jsonify(payload), status


def fail(error: str, code: str = "BAD_REQUEST", status: int = 400, **extra):
    """失败响应。extra 用于携带结构化细节（如逐项校验原因 details）。"""
    payload = {"success": False, "error": error, "code": code}
    payload.update(extra)
    return jsonify(payload), status
