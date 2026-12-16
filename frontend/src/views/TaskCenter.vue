<script setup>
import { computed, onMounted, ref } from 'vue'

import { getTaskTypes } from '../api/platform'
import { describeError } from '../api/request'
import ProgressBar from '../components/ProgressBar.vue'
import StatusBadge from '../components/StatusBadge.vue'
import ToolTimeline from '../components/ToolTimeline.vue'
import { useTaskStore } from '../stores/tasks'

/**
 * 任务台：**平台能力**，不是业务。
 *
 * 它不认识任何具体任务：类型下拉来自 /api/meta/task-types（插件注册），
 * 参数表单来自该类型的 params_schema（插件声明）。
 * 新增一种任务，这一页不需要改。
 */
const store = useTaskStore()

const taskTypes = ref([])
const typeCode = ref('')
const paramsText = ref('{}')
const formError = ref('')
const loadError = ref('')

const current = computed(() => store.current)
const selectedType = computed(
  () => taskTypes.value.find((t) => t.code === typeCode.value) || null,
)
const progressTone = computed(() => {
  const state = current.value?.state
  if (state === 'SUCCEEDED') return 'ok'
  if (state === 'PARTIAL') return 'warn'
  if (state === 'FAILED') return 'danger'
  return 'primary'
})

/** 按 params_schema 生成一份可直接提交的示例参数。 */
function defaultParams(taskType) {
  const schema = taskType?.params_schema || {}
  const props = schema.properties || {}
  const out = {}
  for (const [key, rule] of Object.entries(props)) {
    if (rule.default !== undefined) out[key] = rule.default
    else if (rule.type === 'string') out[key] = ''
    else if (rule.type === 'integer' || rule.type === 'number') out[key] = 0
    else if (rule.type === 'boolean') out[key] = false
  }
  return out
}

function onTypeChange() {
  paramsText.value = JSON.stringify(defaultParams(selectedType.value), null, 2)
  formError.value = ''
}

async function boot() {
  try {
    const data = await getTaskTypes()
    taskTypes.value = data.items || []
    if (taskTypes.value.length) {
      typeCode.value = taskTypes.value[0].code
      paramsText.value = JSON.stringify(defaultParams(taskTypes.value[0]), null, 2)
    }
  } catch (err) {
    loadError.value = describeError(err)
  }
  await store.loadMeta()
  await store.load()
}

async function submit() {
  formError.value = ''
  if (!typeCode.value) {
    formError.value = '没有可用的任务类型：请先启用一个注册了任务类型的插件'
    return
  }
  let params = {}
  if (paramsText.value.trim()) {
    try {
      params = JSON.parse(paramsText.value)
    } catch {
      formError.value = '参数必须是合法 JSON'
      return
    }
  }
  try {
    await store.submit(typeCode.value, params)
  } catch (err) {
    formError.value = describeError(err)
  }
}

function formatTime(iso) {
  if (!iso) return ''
  return iso.replace('T', ' ').replace(/\.\d+$/, '')
}

onMounted(boot)
</script>

<template>
  <div class="page">
    <p v-if="loadError" class="alert danger">{{ loadError }}</p>

    <section class="card">
      <div class="form">
        <label class="field">
          <span class="label">任务类型</span>
          <select v-model="typeCode" class="input" @change="onTypeChange">
            <option v-for="t in taskTypes" :key="t.code" :value="t.code">
              {{ t.title }} · {{ t.code }}
            </option>
            <option v-if="!taskTypes.length" value="">（没有已注册的任务类型）</option>
          </select>
        </label>
        <p v-if="selectedType" class="hint muted">
          {{ selectedType.description || '插件提供的任务类型' }}
          <span class="chip">{{ selectedType.owner }}</span>
        </p>

        <label class="field">
          <span class="label">参数（JSON）</span>
          <textarea v-model="paramsText" class="input mono" rows="5" spellcheck="false" />
        </label>

        <div class="actions">
          <button class="btn btn-primary" :disabled="store.submitting" @click="submit">
            {{ store.submitting ? '提交中…' : '提交任务' }}
          </button>
          <span v-if="formError" class="error">{{ formError }}</span>
        </div>
      </div>
    </section>

    <div class="columns">
      <section class="card list-card">
        <div class="card-head">
          <h2 class="section-title">任务列表</h2>
          <button class="btn btn-ghost" :disabled="store.loading" @click="store.load()">刷新</button>
        </div>
        <ul v-if="store.tasks.length" class="task-list">
          <li
            v-for="task in store.tasks"
            :key="task.id"
            :class="{ active: task.id === current?.id }"
            @click="store.select(task.id)"
          >
            <div class="task-line">
              <span class="mono small">{{ task.id.slice(-6) }}</span>
              <StatusBadge :state="task.state" size="sm" />
            </div>
            <div class="muted small">{{ task.type_title || task.type }}</div>
            <div class="muted small">{{ formatTime(task.created_at) }}</div>
          </li>
        </ul>
        <p v-else class="muted empty">还没有任务。上面选一个类型提交。</p>
      </section>

      <section class="card detail-card">
        <template v-if="current">
          <div class="card-head">
            <h2 class="section-title">
              <span class="mono">{{ current.id?.slice(-8) || '—' }}</span>
              <StatusBadge :state="current.state" />
            </h2>
            <div class="actions">
              <button class="btn btn-ghost" :disabled="store.isTerminal" @click="store.abort()">中止</button>
              <button class="btn btn-ghost" :disabled="!store.isTerminal" @click="store.resume()">续跑</button>
            </div>
          </div>

          <ProgressBar
            :value="store.progress"
            :tone="progressTone"
            :indeterminate="current.state === 'RUNNING'"
          />
          <p class="muted small progress-note">
            第 {{ current.step_count || 0 }} 步 · token {{ current.token_used || 0 }}
            <span v-if="current.error_code"> · 错误码 <code>{{ current.error_code }}</code></span>
            <span v-if="store.streamStatus !== 'idle'"> · 事件流：{{ store.streamStatus }}</span>
          </p>

          <p v-if="current.result?.summary" class="summary">{{ current.result.summary }}</p>

          <ToolTimeline :events="store.events" />
        </template>
        <p v-else class="muted empty">左侧选一个任务查看轨迹；提交后会自动选中。</p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.page { display: flex; flex-direction: column; gap: 14px; height: 100%; }

.card { background: var(--c-surface); border: 1px solid var(--c-border); border-radius: 12px; padding: 16px 18px; }
.card-head { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
.card-head .actions { margin-left: auto; }
.section-title { margin: 0; font-size: 14px; font-weight: 650; display: flex; align-items: center; gap: 8px; }

.form { display: flex; flex-direction: column; gap: 10px; }
.field { display: flex; flex-direction: column; gap: 5px; }
.label { font-size: 12px; color: var(--c-muted); }
.input {
  width: 100%;
  padding: 8px 10px;
  border: 1px solid var(--c-border);
  border-radius: 8px;
  font-size: 13px;
  background: #fff;
  color: inherit;
  font-family: inherit;
}
.mono { font-family: Consolas, 'Courier New', monospace; font-size: 12.5px; }
.hint { margin: 0; font-size: 11.5px; }
.chip { display: inline-block; font-size: 11px; padding: 1px 7px; border-radius: 6px; background: #eef2ff; color: #4338ca; margin-left: 6px; }
.actions { display: flex; align-items: center; gap: 10px; }
.error { color: #b91c1c; font-size: 12.5px; }

.columns { display: grid; grid-template-columns: 300px 1fr; gap: 14px; min-height: 0; flex: 1; }
.list-card, .detail-card { overflow-y: auto; }
.task-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
.task-list li { padding: 8px 10px; border-radius: 8px; cursor: pointer; display: flex; flex-direction: column; gap: 3px; }
.task-list li:hover { background: #f6f8fc; }
.task-list li.active { background: #eef4ff; }
.task-line { display: flex; align-items: center; justify-content: space-between; gap: 8px; }

.progress-note { margin: 6px 0 0; }
.summary { margin: 10px 0 0; padding: 8px 12px; background: #f7f9fc; border-radius: 8px; font-size: 12.5px; }
.alert { margin: 0; padding: 10px 14px; border-radius: 10px; font-size: 13px; }
.alert.danger { background: #fef2f2; color: #b91c1c; }
.small { font-size: 11.5px; }
.empty { margin: 0; }

@media (max-width: 1100px) {
  .columns { grid-template-columns: 1fr; }
}
</style>
