"""E5 数据表：作业步骤与联网来源（表名遵循 plg_<id下划线>_ 约定）。

表归属 tutor.plan；不建跨插件外键，assignment_id 仅存标识。
"""

from core.host import db, new_id, utcnow


class TutorStep(db.Model):
    __tablename__ = "plg_tutor_plan_step"
    __table_args__ = (
        db.UniqueConstraint("assignment_id", "seq", name="uq_tutor_plan_step_assignment_seq"),
    )

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    assignment_id = db.Column(db.String(26), nullable=False, index=True)
    seq = db.Column(db.Integer, nullable=False, default=0)
    action = db.Column(db.Text, nullable=False, default="")
    deliverable = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(16), nullable=False, default="pending")
    knowledge_points = db.Column(db.Text, nullable=False, default="[]")
    covered = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class TutorWebSource(db.Model):
    """空命中时联网搜索返回的参考来源，以及是否已写入知识库的状态。"""

    __tablename__ = "plg_tutor_plan_web_source"
    __table_args__ = (
        db.UniqueConstraint(
            "assignment_id", "step_seq", "url", name="uq_tutor_plan_web_source_step_url"
        ),
    )

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    assignment_id = db.Column(db.String(26), nullable=False, index=True)
    step_seq = db.Column(db.Integer, nullable=False, default=0)
    rank = db.Column(db.Integer, nullable=False, default=0)
    query = db.Column(db.Text, nullable=False, default="")
    url = db.Column(db.String(1024), nullable=False, default="")
    title = db.Column(db.String(500), nullable=False, default="")
    snippet = db.Column(db.Text, nullable=False, default="")
    summary = db.Column(db.Text, nullable=False, default="")
    published_at = db.Column(db.String(64), nullable=False, default="")
    material_ref = db.Column(db.String(80), nullable=False, default="")
    provenance = db.Column(db.String(512), nullable=False, default="")
    kb_item_id = db.Column(db.String(26), nullable=False, default="")
    status = db.Column(db.String(24), nullable=False, default="reference")
    error = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, nullable=False)


MODELS = (TutorStep, TutorWebSource)
