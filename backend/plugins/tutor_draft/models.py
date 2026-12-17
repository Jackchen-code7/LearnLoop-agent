"""E5 数据表：草稿检查记录（表名遵循 plg_<id下划线>_ 约定）。

表归属 tutor.draft；只追加不修改（不提供 update 路径）。
"""

from core.host import db, new_id, utcnow


class TutorDraftRecord(db.Model):
    __tablename__ = "plg_tutor_draft_record"

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    assignment_id = db.Column(db.String(26), nullable=False, index=True)
    step_id = db.Column(db.String(26), nullable=False, default="")
    step_seq = db.Column(db.Integer, nullable=False, default=0)
    body = db.Column(db.Text, nullable=False, default="")
    feedback = db.Column(db.Text, nullable=False, default="{}")
    submitted_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)


MODELS = (TutorDraftRecord,)
