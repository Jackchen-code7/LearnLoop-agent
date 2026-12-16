import { getTask } from './tasks'

/**
 * 任务事件流客户端（D11 验收的核心）。
 *
 * 三层保障，对应需求 7.2 节的三条约束：
 *
 *   1. **断线重连**：EventSource 自带重连，但它只在 CONNECTING 状态自动重试，
 *      且重试间隔不可控。这里额外做两件事：把最后收到的事件号带上
 *      （`?last_event_id=`，后端据此补发，保证"事件不丢"），
 *      以及彻底关闭（CLOSED）时的退避重连。
 *   2. **看门狗**：连接"看起来正常"但 30 秒没有任何事件时主动重建。
 *      半开连接（NAT 超时、代理缓存）不会触发 onerror，只会沉默——
 *      这种"沉默的失败"最误导人，所以必须有超时判据。
 *   3. **降级轮询**：SSE 连续失败超过 3 次就切成 2 秒一次的轮询。
 *      事件流挂了但功能不能全失（RV 里原话），前端仍能看到任务终态。
 */

export const EVENT_TYPES = [
  'task_created', 'task_start', 'planning', 'tool_start',
  'turn', 'need_human', 'resumed', 'skipped', 'snapshot', 'done',
]

const WATCHDOG_MS = 30_000
const MAX_RECONNECT = 3
const POLL_INTERVAL_MS = 2_000

/**
 * 订阅任务事件。
 * @param {string} taskId
 * @param {{ onEvent?: Function, onStatus?: Function, onError?: Function }} handlers
 * @returns {{ close: Function, state: Function }}
 */
export function createTaskStream(taskId, handlers = {}) {
  const { onEvent, onStatus, onError } = handlers

  let source = null
  let lastEventId = 0
  let attempts = 0
  let stopped = false
  let watchdog = null
  let poller = null
  let currentStatus = 'idle'

  const emitStatus = (status, extra = {}) => {
    currentStatus = status
    onStatus?.({ status, lastEventId, ...extra })
  }

  const clearTimers = () => {
    if (watchdog) clearTimeout(watchdog)
    if (poller) clearInterval(poller)
    watchdog = null
    poller = null
  }

  const teardown = () => {
    if (source) {
      source.close()
      source = null
    }
  }

  /** 收到任何事件都推迟看门狗：只要还有数据在流动，就不该判定为僵死。 */
  const armWatchdog = () => {
    if (!watchdog) return
    clearTimeout(watchdog)
    watchdog = setTimeout(() => {
      if (stopped || currentStatus === 'fallback') return
      teardown()
      attempts += 1
      connect()
    }, WATCHDOG_MS)
  }

  function connect() {
    if (stopped) return
    teardown()

    const query = lastEventId > 0 ? `?last_event_id=${lastEventId}` : ''
    emitStatus(attempts > 0 ? 'reconnecting' : 'connecting', { attempt: attempts })

    try {
      source = new EventSource(`/api/tasks/${taskId}/events${query}`)
    } catch (error) {
      onError?.(error)
      startFallback('无法创建事件流')
      return
    }

    source.onopen = () => {
      attempts = 0
      emitStatus('open')
      watchdog = setTimeout(() => {}, 0)   // 占位，真正的计时在 armWatchdog
      armWatchdog()
    }

    source.onerror = () => {
      if (stopped) return
      const closed = !source || source.readyState === EventSource.CLOSED
      emitStatus('reconnecting', { attempt: attempts + 1 })
      if (!closed) return          // 浏览器自己在重连，等它

      attempts += 1
      if (attempts > MAX_RECONNECT) {
        startFallback('事件流多次失败，已切换为轮询')
        return
      }
      setTimeout(() => { if (!stopped) connect() }, Math.min(1000 * attempts, 5000))
    }

    for (const type of EVENT_TYPES) {
      source.addEventListener(type, (event) => {
        const id = Number(event.lastEventId)
        if (Number.isFinite(id) && id > 0) lastEventId = id
        armWatchdog()

        let data = {}
        try {
          data = event.data ? JSON.parse(event.data) : {}
        } catch {
          data = {}
        }
        onEvent?.({ type, data, id: lastEventId })

        if (type === 'done') close()
      })
    }
  }

  function startFallback(reason) {
    teardown()
    clearTimers()
    emitStatus('fallback', { reason })

    poller = setInterval(async () => {
      if (stopped) return
      try {
        const task = await getTask(taskId)
        onEvent?.({ type: 'poll', data: { task } })
        if (task?.state_meta?.terminal) close()
      } catch (error) {
        onError?.(error)
      }
    }, POLL_INTERVAL_MS)
  }

  function close() {
    if (stopped) return
    stopped = true
    clearTimers()
    teardown()
    emitStatus('closed')
  }

  connect()

  return {
    close,
    state: () => ({ status: currentStatus, lastEventId }),
  }
}
