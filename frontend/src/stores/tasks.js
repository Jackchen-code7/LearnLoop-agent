import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { describeError } from '../api/request'
import { createTaskStream } from '../api/sse'
import {
  abortTask, createTask, getStateMeta, getTask, listTasks, listTurns, resumeTask,
} from '../api/tasks'

/**
 * 任务中心的状态。
 *
 * 一个设计前提：**事件流是"当下的证据"，任务对象是"落库的事实"**。
 * 所以两者分开存（`events` vs `current`），并在收到 done / 轮询快照时
 * 用后端任务对象覆盖本地状态——事件可能丢掉一两条，状态不会。
 */
export const useTaskStore = defineStore('tasks', () => {
  const tasks = ref([])
  const current = ref(null)
  const events = ref([])
  const stateMeta = ref({ states: {}, transitions: {} })
  const streamStatus = ref('idle')
  const streamNote = ref('')
  const loading = ref(false)
  const submitting = ref(false)
  const error = ref('')

  let stream = null

  const currentState = computed(() => current.value?.state || '')
  const isTerminal = computed(() => Boolean(current.value?.state_meta?.terminal))
  const toolCards = computed(() => events.value.filter((item) => item.kind === 'tool'))
  const progress = computed(() => {
    const step = current.value?.step_count || 0
    const max = current.value?.planning?.budget?.max_steps || 40
    return Math.min(100, Math.round((step / max) * 100))
  })

  function stateLabel(state) {
    return stateMeta.value.states?.[state]?.text || state || '—'
  }

  function resetEvents() {
    events.value = []
  }

  async function loadMeta() {
    try {
      stateMeta.value = await getStateMeta()
    } catch (err) {
      error.value = describeError(err)
    }
  }

  async function load() {
    loading.value = true
    try {
      const data = await listTasks()
      tasks.value = data.items || []
      if (current.value) {
        const fresh = tasks.value.find((item) => item.id === current.value.id)
        if (fresh) mergeTask(fresh)
      }
    } catch (err) {
      error.value = describeError(err)
    } finally {
      loading.value = false
    }
  }

  /** 把后端任务对象合并进当前任务（保留已收集的 planning 信息）。 */
  function mergeTask(task) {
    const planning = current.value?.planning
    current.value = { ...(current.value || {}), ...task }
    if (planning && !current.value.planning) current.value.planning = planning
  }

  async function refreshCurrent() {
    if (!current.value?.id) return
    try {
      mergeTask(await getTask(current.value.id))
    } catch (err) {
      error.value = describeError(err)
    }
  }

  // -- 事件流 -----------------------------------------------------------
  function handleEvent({ type, data, id }) {
    switch (type) {
      case 'planning':
        current.value = {
          ...(current.value || {}),
          planning: { decider: data.decider, tools: data.tools, budget: data.budget },
        }
        events.value.push({ kind: 'plan', id: `plan-${id}`, text: `决策源 ${data.decider} · 工具 ${data.tools?.length || 0} 个` })
        break

      case 'tool_start': {
        // 先插入"进行中"卡片，turn 到达后再补齐结果——
        // 这样长耗时工具（转写两分钟）在界面上是可见的，而不是转完才出现。
        // 若该 seq 已经有历史卡片（从 /turns 载入过），复用而不是重复插入。
        const existing = events.value.find((item) => item.kind === 'tool' && item.seq === data.seq)
        if (existing) {
          existing.status = 'running'
          existing.reason = data.reason || existing.reason
        } else {
          events.value.push({
            kind: 'tool',
            seq: data.seq,
            tool: data.tool,
            reason: data.reason,
            args: data.args,
            status: 'running',
            startedAt: Date.now(),
          })
        }
        break
      }

      case 'turn': {
        const card = events.value.find((item) => item.kind === 'tool' && item.seq === data.seq)
        if (card) {
          Object.assign(card, {
            status: data.outcome === 'ok' ? 'ok' : 'failed',
            result: data.result,
            error: data.error,
            durationMs: data.duration_ms,
            progress: data.progress,
          })
        } else {
          events.value.push({
            kind: 'tool',
            seq: data.seq,
            tool: data.tool,
            reason: data.decision,
            status: data.outcome === 'ok' ? 'ok' : 'failed',
            result: data.result,
            error: data.error,
            durationMs: data.duration_ms,
          })
        }
        break
      }

      case 'need_human':
        events.value.push({ kind: 'notice', id: `human-${id}`, tone: 'warn', text: `需要确认：${data.question || ''}` })
        break

      case 'snapshot':
        // 只有在"没有任何轨迹"时才提示快照：已经从 /turns 载入过历史的，
        // 这条提示只会让人以为轨迹丢了（服务重启后事件总线为空是常态）
        if (!events.value.some((item) => item.kind === 'tool')) {
          events.value.push({
            kind: 'notice', id: `snap-${id}`, tone: 'muted',
            text: '服务端无实时事件记录，已载入当前状态与历史轨迹',
          })
        }
        break

      case 'done':
        events.value.push({
          kind: 'done',
          id: `done-${id}`,
          state: data.state,
          summary: data.summary,
          text: data.summary || `任务结束：${stateLabel(data.state)}`,
        })
        break

      case 'poll':
        // 降级轮询拿到的是整份任务对象
        mergeTask(data.task)
        break

      default:
        break
    }

    if (type === 'done' || type === 'poll') refreshCurrent()
  }

  /** 从库里读历史轨迹（服务重启后事件总线为空，只能靠它回看）。 */
  async function loadHistory(taskId) {
    try {
      const [task, turns] = await Promise.all([getTask(taskId), listTurns(taskId)])
      if (current.value?.id !== taskId) return       // 期间切换了任务，丢弃
      mergeTask(task)
      for (const turn of turns.items || []) {
        events.value.push({
          kind: 'tool',
          seq: turn.seq,
          tool: turn.tool,
          reason: turn.decision,
          status: turn.outcome === 'ok' ? 'ok' : 'failed',
          result: turn.output,
          error: turn.outcome === 'failed' ? turn.output : '',
          durationMs: turn.duration_ms,
          historical: true,
        })
      }
    } catch {
      /* 历史轨迹读不到不影响实时订阅 */
    }
  }

  function select(taskId) {
    if (!taskId) {
      disconnect()
      current.value = null
      resetEvents()
      return
    }
    if (current.value?.id === taskId && stream) return

    disconnect()
    resetEvents()
    streamStatus.value = 'connecting'
    streamNote.value = ''
    current.value = { id: taskId, state: 'QUEUED', state_meta: {}, step_count: 0 }

    // 顺序：先落历史轨迹，再订阅实时事件。
    // 反过来的话，实时到达的 turn 可能先于历史加载落位，事件顺序就乱了。
    loadHistory(taskId).finally(() => {
      if (current.value?.id !== taskId) return
      stream = createTaskStream(taskId, {
        onEvent: handleEvent,
        onStatus: ({ status, reason }) => {
          streamStatus.value = status
          streamNote.value = reason || ''
        },
        onError: (err) => { error.value = describeError(err) },
      })
    })
  }

  function disconnect() {
    if (stream) {
      stream.close()
      stream = null
    }
    streamStatus.value = 'idle'
    streamNote.value = ''
  }

  // -- 动作 -------------------------------------------------------------
  async function submit(type, params) {
    submitting.value = true
    error.value = ''
    try {
      const task = await createTask(type, params)
      await load()
      select(task.id)
      return task
    } catch (err) {
      error.value = describeError(err)
      throw err
    } finally {
      submitting.value = false
    }
  }

  async function abort() {
    if (!current.value?.id) return
    try {
      await abortTask(current.value.id)
      await refreshCurrent()
      await load()
    } catch (err) {
      error.value = describeError(err)
    }
  }

  async function resume() {
    if (!current.value?.id) return
    try {
      await resumeTask(current.value.id)
      await load()
      select(current.value.id)
    } catch (err) {
      error.value = describeError(err)
    }
  }

  return {
    // 状态
    tasks, current, events, stateMeta, streamStatus, streamNote,
    loading, submitting, error,
    // 派生
    currentState, isTerminal, toolCards, progress,
    // 方法
    loadMeta, load, select, disconnect, submit, abort, resume,
    refreshCurrent, stateLabel,
  }
})
