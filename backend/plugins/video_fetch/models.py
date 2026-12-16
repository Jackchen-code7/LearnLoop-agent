"""E5 数据表：视频来源与段落（契约第四节，表名遵循 plg_<id下划线>_ 约定）。

两张表同属 video.fetch；video.transcribe / video.entry 通过本插件的内部工具读写，
不直接访问这些表。
"""

from core.host import db, new_id, utcnow


class VideoSource(db.Model):
    """视频来源记录：输入、抓取结果、转写/分块/入库进度与质量标记。"""

    __tablename__ = "plg_video_fetch_source"

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    url = db.Column(db.Text, nullable=True)
    file_id = db.Column(db.String(64), nullable=True)
    local_path = db.Column(db.Text, nullable=True)
    title = db.Column(db.String(500), nullable=False, default="")
    duration = db.Column(db.Float, nullable=False, default=0.0)
    state = db.Column(db.String(32), nullable=False, default="queued", index=True)
    error_code = db.Column(db.String(64), nullable=False, default="")
    quality = db.Column(db.String(16), nullable=False, default="")
    warnings_json = db.Column(db.Text, nullable=False, default="[]")
    stats_json = db.Column(db.Text, nullable=False, default="{}")
    task_id = db.Column(db.String(26), nullable=False, default="", index=True)
    transcribe_cursor = db.Column(db.Float, nullable=False, default=0.0)
    transcribe_done = db.Column(db.Boolean, nullable=False, default=False)
    chunks_json = db.Column(db.Text, nullable=False, default="[]")
    chunks_done = db.Column(db.Boolean, nullable=False, default=False)
    chunks_count = db.Column(db.Integer, nullable=False, default=0)
    ingest_cursor = db.Column(db.Integer, nullable=False, default=0)
    ingest_done = db.Column(db.Boolean, nullable=False, default=False)
    indexed_count = db.Column(db.Integer, nullable=False, default=0)
    skipped_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class VideoSegment(db.Model):
    """转写段落（保留段），供时间轴展示与时间戳分块。"""

    __tablename__ = "plg_video_fetch_segment"
    __table_args__ = (
        db.UniqueConstraint("source_id", "seq", name="uq_video_fetch_segment_source_seq"),
    )

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    source_id = db.Column(
        db.String(26),
        db.ForeignKey("plg_video_fetch_source.id"),
        nullable=False,
        index=True,
    )
    seq = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    start_sec = db.Column(db.Float, nullable=False, default=0.0)
    end_sec = db.Column(db.Float, nullable=False, default=0.0)
    confidence = db.Column(db.Float, nullable=False, default=0.0)
    low_confidence = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


MODELS = (VideoSource, VideoSegment)
