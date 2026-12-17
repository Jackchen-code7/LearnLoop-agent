"""E5 数据表：作业记录（表名遵循 plg_<id下划线>_ 约定）。

表归属 tutor.parse；组内其他插件只能通过本插件的内部工具读写，不直接访问本表。
"""

from core.host import db, new_id, utcnow


class TutorAssignment(db.Model):
    """作业记录：原始输入、解析结果与当前帮助级别。"""

    __tablename__ = "plg_tutor_parse_assignment"

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    title = db.Column(db.String(200), nullable=False, default="")
    raw_input = db.Column(db.Text, nullable=False, default="")
    raw_kind = db.Column(db.String(16), nullable=False, default="text")
    parsed = db.Column(db.Text, nullable=False, default="{}")
    assist_level = db.Column(db.String(4), nullable=False, default="L1")
    # 作业级开关（默认关闭；旧库通过 store._ensure_columns 启动后按需 ALTER 补列）
    web_search_enabled = db.Column(db.Boolean, nullable=False, default=False)
    kb_expand_enabled = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=utcnow, nullable=False)


MODELS = (TutorAssignment,)
