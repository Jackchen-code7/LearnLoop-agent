"""资料库接口，响应格式与平台 request.js 一致。"""

from pathlib import Path

from flask import Blueprint, jsonify, request

from core.host import DomainError, create_task, db, delete_upload, get_logger, get_setting, save_upload

from .models import Material
from .service import store

bp = Blueprint("ingest_entry_api", __name__, url_prefix="/api/plugins/ingest")


def _ok(data, status=200):
    return jsonify(success=True, data=data), status


def _fail(code, reason, status=400):
    return jsonify(success=False, code=code, error=reason), status


@bp.post("/upload")
def upload():
    file = request.files.get("file")
    if file is None or not file.filename:
        return _fail("INGEST_FILE_MISSING", "请选择要上传的文件")
    allowed = get_setting("ingest.allowed_forms", "")
    forms = {name.strip().lower().lstrip(".") for name in allowed.split(",")}
    if Path(file.filename).suffix[1:].lower() not in forms:
        return _fail("INGEST_UNSUPPORTED_FORM", f"文件格式未启用，请选择以下格式的文件：{allowed}")
    try:
        meta = save_upload(file)
    except DomainError as exc:
        if exc.code == "EMPTY_FILE":
            return _fail("INGEST_EMPTY_CONTENT", "文件为空，请选择有文字内容的文件")
        return _fail(exc.code, exc.message, 413 if exc.code == "FILE_TOO_LARGE" else 400)

    file_id = meta["id"]
    try:
        # Host 创建任务时提交当前事务，入队之前资料行已经可见。
        row = store.add_material(file_id, meta["name"], meta["size"])
        task_id = create_task("ingest_document", {"file_id": file_id})
    except Exception as exc:
        db.session.rollback()
        if db.session.get(Material, file_id) is None:
            delete_upload(file_id)
        if isinstance(exc, DomainError):
            return _fail(exc.code, exc.message, 503)
        get_logger("ingest.entry").exception("无法提交资料任务")
        return _fail("INTERNAL", "无法创建入库任务，请检查存储空间后重试", 500)

    # 后台线程可能已执行 begin，只关联任务，避免回写旧状态。
    db.session.query(Material).filter_by(id=file_id, task_id=None).update({"task_id": task_id})
    db.session.commit()
    return _ok({"material_id": row.id, "file_id": file_id, "task_id": task_id,
                "state": row.state}, 202)


@bp.get("/materials")
def list_materials():
    try:
        limit = int(request.args.get("limit", 30))
        offset = int(request.args.get("offset", 0))
    except ValueError:
        return _fail("BAD_PARAMS", "limit 和 offset 必须为整数")
    if not 1 <= limit <= 100 or offset < 0:
        return _fail("BAD_PARAMS", "每页可取 1 到 100 条，起始位置不能为负数")
    query = db.session.query(Material)
    rows = query.order_by(Material.created_at.desc(), Material.id.desc()).offset(offset).limit(limit)
    return _ok({"items": [store.describe(row) for row in rows], "total": query.count()})


@bp.get("/materials/<material_id>")
def get_material(material_id):
    row = db.session.get(Material, material_id)
    if row is None:
        return _fail("NOT_FOUND", "资料不存在或已删除", 404)
    return _ok(store.describe(row, detail=True))


@bp.delete("/materials/<material_id>")
def delete_material(material_id):
    row = db.session.get(Material, material_id)
    if row is None:
        return _fail("NOT_FOUND", "资料不存在或已删除", 404)
    if store.status(row)[0] in ("queued", "processing"):
        return _fail("BAD_STATE", "资料正在处理，请等待任务结束或先在任务台中止", 409)
    # 只删除当前版本，外键级联清除预览块，保留 W0 原文件和 W1 条目。
    removed = db.session.query(Material).filter_by(
        id=row.id, state=row.state, task_id=row.task_id,
    ).delete(synchronize_session=False)
    if not removed:
        db.session.rollback()
        return _fail("BAD_STATE", "资料状态已更新，请刷新列表", 409)
    db.session.commit()
    return _ok({"deleted": True, "material_id": material_id})
