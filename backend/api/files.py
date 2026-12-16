"""平台文件接口：上传 / 下载 / 删除（W0）。

与 Host API（`core.host.save_upload`）共用 `core.files` 实现。
插件内部应调用 Host API；HTTP 接口供前端与其他客户端使用。

接口：
  POST   /api/files            表单字段 file（multipart）→ {id, name, size, path}
  GET    /api/files/<id>       下载原文件
  DELETE /api/files/<id>       删除
"""

from flask import Blueprint, request, send_file

from api._common import fail, ok
from core import files as file_store
from core.errors import DomainError

bp = Blueprint("files", __name__, url_prefix="/api/files")


@bp.post("")
def upload():
    file_obj = request.files.get("file")
    if file_obj is None:
        return fail("缺少表单字段 file", "BAD_PARAMS")
    try:
        meta = file_store.save_upload(file_obj)
    except DomainError as exc:
        return fail(exc.message, exc.code, 400)
    return ok(meta, 201)


@bp.get("/<file_id>")
def download(file_id: str):
    path = file_store.file_path(file_id)
    if path is None:
        return fail("文件不存在", "NOT_FOUND", 404)
    return send_file(path, as_attachment=True, download_name=path.name)


@bp.delete("/<file_id>")
def delete(file_id: str):
    if not file_store.delete_upload(file_id):
        return fail("文件不存在", "NOT_FOUND", 404)
    return ok({"deleted": True})
