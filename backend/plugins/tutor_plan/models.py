"""E5 数据表：作业步骤（表名遵循 plg_<id下划线>_ 约定）。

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


MODELS = (TutorStep,)
