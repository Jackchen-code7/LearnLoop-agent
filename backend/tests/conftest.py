"""测试夹具。

两条纪律：

1. 每个测试用**独立的临时数据目录**（MKAP_DATA_DIR），绝不碰真实的 data/mkap.db。
2. 每次建 app 之前清空注册表——注册表是进程级全局状态，
   跨测试残留会让"第二个测试莫名失败"。
"""

import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("MKAP_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MKAP_PLUGINS_DIR", str(BACKEND / "plugins"))

    from core.registry import reset_all

    reset_all()

    from app import create_app

    application = create_app(start_runner=False)   # 执行器由测试手动驱动，避免线程间抢 app 上下文
    application.config.update(TESTING=True)

    yield application

    reset_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def execute(app):
    """同步执行一个排队中的任务（替代后台执行器）。"""

    def _run(task_id: str):
        from agent.loop import run_task
        from config import constants
        from infra import state as state_mod

        with app.app_context():
            ok, msg = state_mod.transition(
                task_id, constants.TASK_RUNNING, expect=constants.TASK_QUEUED
            )
            assert ok, msg
            return run_task(task_id)

    return _run
