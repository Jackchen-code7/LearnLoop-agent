"""资料与分块由入口插件维护，跨组只传稳定标识。"""

from core.host import db, new_id, utcnow


class Material(db.Model):
    __tablename__ = "plg_ingest_material"

    # 每个上传文件对应一份资料，沿用平台的稳定标识，重试时保持 W1 出处不变。
    id = db.Column(db.String(26), primary_key=True)
    file_id = db.Column(db.String(26), unique=True, nullable=False)
    task_id = db.Column(db.String(26), index=True)
    title = db.Column(db.String(120), nullable=False)
    form = db.Column(db.String(16), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    state = db.Column(db.String(16), nullable=False, default="queued")
    error_code = db.Column(db.String(80))
    reason = db.Column(db.Text)
    warnings = db.Column(db.JSON, nullable=False, default=list)
    chunk_count = db.Column(db.Integer, nullable=False, default=0)
    indexed_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)


class Chunk(db.Model):
    __tablename__ = "plg_ingest_chunk"
    __table_args__ = (
        db.UniqueConstraint("material_id", "seq"),
        db.UniqueConstraint("material_id", "provenance"),
    )

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    material_id = db.Column(db.String(26), db.ForeignKey(
        "plg_ingest_material.id", ondelete="CASCADE",
    ), nullable=False)
    seq = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    provenance = db.Column(db.String(512), nullable=False)
    location = db.Column(db.JSON, nullable=False)


MODELS = (Material, Chunk)
