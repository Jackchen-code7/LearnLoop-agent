"""E5 数据表：级别留痕与弱项记录（表名遵循 plg_<id下划线>_ 约定）。

表归属 tutor.guide；不建跨插件外键，assignment_id 仅存标识。
"""

from core.host import db, new_id, utcnow


class TutorLevelLog(db.Model):
    __tablename__ = "plg_tutor_guide_level_log"

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    assignment_id = db.Column(db.String(26), nullable=False, index=True)
    from_level = db.Column(db.String(4), nullable=False, default="")
    to_level = db.Column(db.String(4), nullable=False, default="")
    reason = db.Column(db.String(200), nullable=False, default="")
    changed_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)


class TutorWeakpoint(db.Model):
    __tablename__ = "plg_tutor_guide_weakpoint"
    __table_args__ = (
        db.UniqueConstraint("assignment_id", "topic", name="uq_tutor_guide_weakpoint_assignment_topic"),
    )

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    assignment_id = db.Column(db.String(26), nullable=False, index=True)
    topic = db.Column(db.String(300), nullable=False, default="")
    severity = db.Column(db.Float, nullable=False, default=0.6)
    source = db.Column(db.String(16), nullable=False, default="homework")
    ref = db.Column(db.String(160), nullable=False, default="")
    updated_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)


MODELS = (TutorLevelLog, TutorWeakpoint)
