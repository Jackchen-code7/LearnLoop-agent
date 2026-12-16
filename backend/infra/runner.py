"""单线程任务执行器。

为什么单线程：同一时刻只允许一个任务处于执行状态。单机场景下多 worker
只带来锁竞争与资源争抢，不带来收益。

为什么与控制面分离：长任务跑在请求线程里，界面必然卡死。
职责边界：执行器只负责"取任务 + 置 RUNNING + 交给编排循环 + 兜底异常"，
真正的决策与执行全部在 agent/loop.py——换编排实现不需要动执行器。
"""

import logging
import queue
import threading

from config import constants
from infra import state as state_mod
from infra.bus import bus

log = logging.getLogger(__name__)


class TaskRunner:
    def __init__(self) -> None:
        self._queue: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._app = None
        self._current: str | None = None

    # -- 生命周期 ---------------------------------------------------------
    def start(self, app) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._app = app
        self._thread = threading.Thread(
            target=self._loop, name="mkapp-task-runner", daemon=True
        )
        self._thread.start()
        log.info("task runner started")

    def submit(self, task_id: str) -> None:
        self._queue.put(task_id)

    @property
    def current_task(self) -> str | None:
        return self._current

    def queue_size(self) -> int:
        return self._queue.qsize()

    # -- 执行循环 ---------------------------------------------------------
    def _loop(self) -> None:
        while True:
            task_id = self._queue.get()
            try:
                if task_id is None:
                    break
                with self._app.app_context():
                    self._run_one(task_id)
            except Exception:  # noqa: BLE001
                log.exception("runner failed on task %s", task_id)
            finally:
                self._queue.task_done()

    def _run_one(self, task_id: str) -> None:
        self._current = task_id
        try:
            ok, msg = state_mod.transition(
                task_id, constants.TASK_RUNNING, expect=constants.TASK_QUEUED
            )
            if not ok:
                # 状态不允许执行（可能已被中止或已完成），不视为错误
                bus.publish(task_id, "skipped", {"reason": msg})
                return

            bus.publish(task_id, "task_start", {"task_id": task_id})

            # 延迟导入：避免 app 启动时把编排层整棵依赖树拉进来
            from agent.loop import run_task

            run_task(task_id)

        except Exception as exc:  # noqa: BLE001
            log.exception("execute error")
            state_mod.transition(task_id, constants.TASK_FAILED, error_code="EXEC_ERROR")
            bus.publish(task_id, "done", {
                "state": constants.TASK_FAILED,
                "error": str(exc),
            })
        finally:
            self._current = None


runner = TaskRunner()
