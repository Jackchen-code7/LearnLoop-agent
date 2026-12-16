"""E5 数据表扩展点。

两条硬规则（公约第 5 条）：

1. 表名必须以 `plg_<插件 id 下划线>_` 开头。平台靠前缀判断"这张表该不该存在"，
   插件被禁用后其表不应影响平台库结构。
2. 只能用 `core.host.db` 这一个 SQLAlchemy 实例，不要自己 create_engine。

`MODELS` 这个属性名会被加载器用来"确认模型模块已导入"；真正的表注册发生在
`import` 本模块时（db.Model 的元类自动登记），所以它必须在建表前被导入。
"""

from core.host import db, new_id, utcnow


class DemoNote(db.Model):
    """本插件自己的表。平台不读它，插件被禁用后它只是躺在库里不影响任何东西。"""

    __tablename__ = "plg_demo_full_note"

    id = db.Column(db.String(26), primary_key=True, default=new_id)
    task_id = db.Column(db.String(26), index=True)
    body = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)


MODELS = (DemoNote,)
