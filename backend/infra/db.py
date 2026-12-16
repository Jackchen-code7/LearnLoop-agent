"""数据库初始化与连接管理。

关键取舍：单机 + 多线程（Flask 请求线程 + 任务执行线程）同时访问 SQLite，
必须关闭 check_same_thread 并启用 WAL，否则会遇到间歇性 "database is locked"，
且极难复现。

**建表顺序依赖**：插件的模型必须在 `create_all()` 之前被导入，
否则插件表不会被创建。装配顺序由 app.py 固定，不依赖 import 的副作用顺序。
"""

from sqlalchemy import event, inspect, text

from config.settings import db_uri, ensure_dirs
from infra.models import db


def init_app(app) -> None:
    """绑定 Flask 应用并完成建表。"""
    ensure_dirs()
    app.config["SQLALCHEMY_DATABASE_URI"] = db_uri()
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "connect_args": {
            "check_same_thread": False,   # 允许跨线程使用同一连接池
            "timeout": 30,                # 锁等待上限（秒），避免立即抛 locked
        },
        "pool_pre_ping": True,
    }
    db.init_app(app)

    with app.app_context():
        # 连接级 PRAGMA 必须在第一条连接建立前注册：create_all() 会先从连接池
        # 取第一条连接。若此时监听器还没挂上，这条连接的外键检查是关闭的，
        # 而之后新建的连接（例如任务 worker 线程）是开启的——两条连接行为
        # 不一致，会让外键顺序问题在测试中潜伏、到真实任务里才暴露。
        _register_pragmas(db.engine)
        db.create_all()
        _apply_pragmas()


def _apply_pragmas() -> None:
    """WAL 是库级设置，写入一次即持久化到数据库头。"""
    try:
        db.session.execute(text("PRAGMA journal_mode=WAL"))
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()


def _register_pragmas(engine) -> None:
    """外键约束与同步级别是连接级设置，需每次建立连接时生效。"""

    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_connection, connection_record):  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()


def table_names() -> list[str]:
    """当前库中的表名，供健康检查与自检脚本使用。"""
    return sorted(inspect(db.engine).get_table_names())


def row_count(table: str) -> int:
    """指定表的行数，供健康检查展示。"""
    try:
        return int(db.session.execute(text(f'SELECT COUNT(*) FROM "{table}"')).scalar() or 0)
    except Exception:  # noqa: BLE001
        return -1
