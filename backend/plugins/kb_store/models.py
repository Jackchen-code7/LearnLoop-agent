"""E5 数据表：知识条目与向量（W1 契约第三节）。

表名遵循 `plg_<插件 id 下划线>_*`：kb.store → `plg_kb_store_*`。
两张表同属本插件，向量表通过同插件内外键指向条目表。
"""

from core.host import db, new_id, utcnow


class KbItem(db.Model):
    """知识条目。`provenance` 唯一，是写入幂等的依据。"""

    __tablename__ = "plg_kb_store_item"

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    text = db.Column(db.Text, nullable=False)
    provenance = db.Column(db.String(512), nullable=False, unique=True, index=True)
    source_ref = db.Column(db.String(255), nullable=False, index=True)
    source_type = db.Column(db.String(32), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)


class KbEmbedding(db.Model):
    """条目的向量。`vector` 为 float32 小端字节串，`dim` 为维度数。"""

    __tablename__ = "plg_kb_store_embedding"

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    item_id = db.Column(
        db.String(26),
        db.ForeignKey("plg_kb_store_item.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    vector = db.Column(db.LargeBinary, nullable=False)
    dim = db.Column(db.Integer, nullable=False)
    model = db.Column(db.String(200), nullable=False, default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)


MODELS = (KbItem, KbEmbedding)
