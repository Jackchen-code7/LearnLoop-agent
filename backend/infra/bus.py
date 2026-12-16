"""事件总线：任务执行过程中的事件分发与补发。

设计目标（需求 7.2 节）：
  - 每个任务一条独立通道，事件有序
  - 断线重连可按 Last-Event-ID 补发，不静默跳段
  - 通道失败不导致功能全失（前端可退化为查询快照）

实现取舍：历史事件保存在进程内环形缓冲，不落库。
理由：SSE 断线通常来自网络抖动或页面刷新，进程内补发已覆盖；
进程重启后前端收到的是"当前状态快照"，此时任务状态本身已由数据库保证一致。
"""

import json
import threading
import time
from collections import deque


class TaskChannel:
    """单个任务的事件通道。"""

    def __init__(self, history_size: int = 500):
        self._seq = 0
        self._history: deque = deque(maxlen=history_size)
        self._subs: list = []
        self._lock = threading.Lock()
        self.closed = False

    def publish(self, event_type: str, data: dict) -> dict:
        with self._lock:
            self._seq += 1
            event = {
                "seq": self._seq,
                "type": event_type,
                "ts": time.time(),
                "data": data,
            }
            self._history.append(event)
            targets = list(self._subs)
            if event_type == "done":
                self.closed = True
        for q in targets:
            try:
                q.put(event)
            except Exception:  # noqa: BLE001
                pass
        return event

    def subscribe(self):
        import queue as _queue

        q: _queue.Queue = _queue.Queue(maxsize=1000)
        with self._lock:
            self._subs.append(q)
        return q

    def unsubscribe(self, q) -> None:
        with self._lock:
            if q in self._subs:
                self._subs.remove(q)

    def history_since(self, since_seq: int = 0) -> list[dict]:
        with self._lock:
            return [e for e in self._history if e["seq"] > since_seq]

    def last_seq(self) -> int:
        with self._lock:
            return self._seq

    def close(self) -> None:
        with self._lock:
            self.closed = True


class EventBus:
    """按任务标识路由的通道集合。"""

    def __init__(self):
        self._channels: dict[str, TaskChannel] = {}
        self._lock = threading.Lock()

    def channel(self, task_id: str) -> TaskChannel:
        with self._lock:
            ch = self._channels.get(task_id)
            if ch is None:
                ch = TaskChannel()
                self._channels[task_id] = ch
            return ch

    def publish(self, task_id: str, event_type: str, data: dict | None = None) -> dict:
        return self.channel(task_id).publish(event_type, data or {})

    def subscribe(self, task_id: str):
        return self.channel(task_id).subscribe()

    def unsubscribe(self, task_id: str, q) -> None:
        self.channel(task_id).unsubscribe(q)

    def history_since(self, task_id: str, since_seq: int = 0) -> list[dict]:
        return self.channel(task_id).history_since(since_seq)

    def drop(self, task_id: str) -> None:
        """任务彻底结束后释放通道，避免长期占用内存。"""
        with self._lock:
            self._channels.pop(task_id, None)

    def format_sse(self, event: dict) -> str:
        """按 SSE 规范序列化一条事件。"""
        payload = json.dumps(event["data"], ensure_ascii=False)
        return f"id: {event['seq']}\nevent: {event['type']}\ndata: {payload}\n\n"


bus = EventBus()
