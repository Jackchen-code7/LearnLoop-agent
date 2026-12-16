"""SSE 事件流：任务进度的唯一推送通道。

需求 7.2 节约束：
  - 断线重连按 Last-Event-ID 补发，不静默跳段
  - 事件有序
  - 通道失败时功能不全失（前端可退化为查询快照）

选 SSE 而非 WebSocket 的理由：本场景只有"服务端告诉前端进展"这一个方向，
SSE 是纯 HTTP、自带重连、过代理友好；WebSocket 需要额外处理心跳、粘性与双向协议。
"""

import queue as queue_mod

from flask import Blueprint, Response, request, stream_with_context

from api._common import fail
from config import constants
from infra.bus import bus
from infra.models import Task, db
from utils.ids import is_valid_id

bp = Blueprint("events", __name__, url_prefix="/api")

# 心跳间隔（秒）。过代理时防止空闲连接被掐断。
PING_INTERVAL = 15


def _snapshot_event(task: Task) -> dict:
    return {
        "seq": 0,
        "type": "snapshot",
        "data": {
            "task_id": task.id,
            "state": task.state,
            "state_meta": constants.TASK_STATE_META.get(task.state, {}),
            "note": "历史事件已过期，以下是当前状态快照",
        },
    }


@bp.get("/tasks/<task_id>/events")
def task_events(task_id: str):
    if not is_valid_id(task_id):
        return fail("任务标识格式非法", "BAD_ID")

    task = db.session.get(Task, task_id)
    if task is None:
        return fail("任务不存在", "NOT_FOUND", 404)

    # 补发起点支持两种来源：标准的 Last-Event-ID 头（浏览器 EventSource 自动带），
    # 以及查询参数（前端手动重连时用，因为新建 EventSource 时无法设置请求头）。
    raw_last = request.headers.get("Last-Event-ID") or request.args.get("last_event_id", "")
    since = int(raw_last) if str(raw_last).isdigit() else 0
    terminal = constants.TASK_STATE_META.get(task.state, {}).get("terminal", False)
    has_history = bus.channel(task_id).last_seq() > 0

    def generate():
        # 场景一：进程重启后历史已丢失，直接给当前状态快照并收尾
        if not has_history:
            yield bus.format_sse(_snapshot_event(task))
            if terminal:
                yield "event: done\ndata: {\"state\": \"%s\"}\n\n" % task.state
                return

        # 场景二：按 Last-Event-ID 补发断线期间遗漏的事件
        for ev in bus.history_since(task_id, since):
            yield bus.format_sse(ev)
            if ev["type"] == "done":
                return

        # 场景三：已到终态且补发完毕，无需挂起连接
        if terminal:
            yield "event: done\ndata: {\"state\": \"%s\"}\n\n" % task.state
            return

        # 场景四：实时订阅后续事件
        q = bus.subscribe(task_id)
        try:
            while True:
                try:
                    ev = q.get(timeout=PING_INTERVAL)
                except queue_mod.Empty:
                    yield ": ping\n\n"       # SSE 注释行，仅用于保活
                    continue
                yield bus.format_sse(ev)
                if ev["type"] == "done":
                    return
        finally:
            bus.unsubscribe(task_id, q)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # 反向代理不缓冲
            "Connection": "keep-alive",
        },
    )
