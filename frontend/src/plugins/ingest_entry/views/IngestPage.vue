<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { describeError } from '../../../api/request'
import { createTask, getTask } from '../../../api/tasks'
import { deleteMaterial, fileSize, getMaterial, listMaterials } from '../api'
import UploadPanel from './UploadPanel.vue'
import MaterialPreview from './MaterialPreview.vue'

const states = { queued: '待解析', processing: '解析中', indexed: '已入库', failed: '失败' }
const limit = 12
const offset = ref(0)
const total = ref(0)
const rows = ref([])
const active = ref(null)
const detail = ref(null)
const error = ref('')
const loading = ref(false)
const saving = ref(false)
const pending = ref(null)
const current = computed(() => rows.value.find(item => item.id === active.value))
let generation = 0
let timer

function inProgress(row) {
  return row.state === 'queued' || row.state === 'processing'
}

async function refresh(id = active.value, start = offset.value) {
  const version = ++generation
  clearTimeout(timer)
  error.value = ''
  loading.value = true
  try {
    const data = await listMaterials(limit, start)
    if (version !== generation) return
    if (!data.items.length && start > 0) return refresh(null, Math.max(0, start - limit))

    // 从任务台创建的重试在轮到它执行时才会写回资料的 task_id。
    if (pending.value) {
      const retry = pending.value
      const row = data.items.find(item => item.id === retry.id)
      if (row?.task_id === retry.taskId) pending.value = null
      else {
        const task = await getTask(retry.taskId)
        if (version !== generation) return
        if (task.state_meta.terminal) {
          pending.value = null
          return refresh(id, start)
        }
        if (row) row.state = 'queued'
      }
    }
    offset.value = start
    total.value = data.total
    rows.value = data.items
    active.value = data.items.find(item => item.id === id)?.id ?? data.items[0]?.id ?? null
    const row = current.value
    if (detail.value?.id !== active.value || (row && inProgress(row))) detail.value = null
    // 解析期间只轮询轻量列表，完成或失败时再获取全文。
    if (row && !inProgress(row)) {
      const result = await getMaterial(row.id)
      if (version === generation) detail.value = result
    }
  } catch (err) {
    if (version === generation) error.value = describeError(err)
  } finally {
    if (version === generation) {
      loading.value = false
      if (!error.value && (rows.value.some(inProgress) || pending.value)) {
        timer = setTimeout(() => refresh(), 1500)
      }
    }
  }
}

async function act(action) {
  const row = current.value
  if (saving.value || !row || inProgress(row)) return
  if (action === 'delete' && !window.confirm(
    `删除「${row.title}」的资料记录和预览？原始上传文件及已入库的知识条目会保留。`,
  )) return

  saving.value = true
  try {
    if (action === 'delete') {
      await deleteMaterial(row.id)
      await refresh(null)
    } else {
      const task = await createTask('ingest_document', { file_id: row.file_id })
      pending.value = { id: row.id, taskId: task.id }
      await refresh(row.id)
    }
  } catch (err) {
    error.value = describeError(err)
  } finally {
    saving.value = false
  }
}

onMounted(() => refresh())
onBeforeUnmount(() => {
  generation++
  clearTimeout(timer)
})
</script>

<template>
  <div class="library">
    <UploadPanel @uploaded="id => refresh(id, 0)" />
    <div v-if="error" class="error row" role="alert">
      {{ error }} <button class="btn btn-sm" @click="refresh()">重试</button>
    </div>
    <div class="panes">
      <section class="card">
        <header class="row">
          <h2 class="section-title">资料列表</h2>
          <span class="count">{{ total }} 份</span>
          <button class="btn btn-sm btn-ghost" :disabled="loading" @click="refresh()">刷新</button>
        </header>
        <p v-if="!rows.length" class="empty">{{ loading ? '正在加载…' : '暂无资料，上传课件后可在这里查看进度。' }}</p>
        <button v-for="item in rows" :key="item.id" class="item" :aria-pressed="item.id === active"
                :disabled="saving" @click="refresh(item.id)">
          <span class="format" :data-form="item.form">{{ item.form.toUpperCase() }}</span>
          <span class="name">
            <strong :title="item.title">{{ item.title }}</strong>
            <small>{{ fileSize(item.size) }} · {{ item.chunk_count }} 块</small>
          </span>
          <span class="badge" :data-state="item.state">{{ states[item.state] }}</span>
        </button>
        <footer v-if="total > limit" class="row">
          <button class="btn btn-sm" :disabled="loading || offset === 0"
                  @click="refresh(null, offset - limit)">上一页</button>
          {{ offset / limit + 1 }} / {{ Math.ceil(total / limit) }}
          <button class="btn btn-sm" :disabled="loading || offset + limit >= total"
                  @click="refresh(null, offset + limit)">下一页</button>
        </footer>
      </section>
      <section class="card">
        <header class="row">
          <h2 class="section-title">内容预览</h2>
          <span class="spacer"></span>
          <button v-if="current?.state === 'failed'" class="btn btn-sm btn-primary"
                  :disabled="saving || !!pending" @click="act('retry')">重新入库</button>
          <button v-if="current" class="btn btn-sm btn-ghost remove"
                  :disabled="saving || inProgress(current)" @click="act('delete')">删除</button>
        </header>
        <p v-if="!current" class="empty">选择一份资料，查看文本与出处。</p>
        <p v-else-if="inProgress(current)" role="status" class="empty">
          {{ current.title }} · {{ states[current.state] }}
          <span v-if="current.chunk_count">，已写入 {{ current.indexed_count }} / {{ current.chunk_count }} 块</span>
        </p>
        <MaterialPreview v-else-if="detail" :key="detail.id" :material="detail" />
        <p v-else-if="loading" class="empty">正在读取资料…</p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.library { container-type: inline-size; max-width: 1440px; margin: 0 auto; }
.panes { display: grid; grid-template-columns: minmax(320px, 2fr) minmax(0, 3fr); gap: 18px; margin-top: 18px; }
header, footer { min-height: 56px; padding: 12px 18px; }
header { border-bottom: 1px solid var(--c-border); }
footer { justify-content: center; color: var(--c-text-2); }
.count { margin-right: auto; color: var(--c-text-2); font-size: 12px; }
.item {
  width: 100%;
  display: grid;
  grid-template-columns: 42px minmax(0, 1fr) auto;
  align-items: center;
  text-align: left;
  padding: 16px 18px;
  gap: 12px;
  color: inherit;
  border: 0;
  border-bottom: 1px solid var(--c-border);
  background: transparent;
  cursor: pointer;
}
.item:hover { background: var(--c-surface-2); }
.item[aria-pressed=true] { background: var(--c-primary-soft); box-shadow: inset 3px 0 var(--c-primary); }
.item:last-child { border-bottom: 0; border-radius: 0 0 var(--radius) var(--radius); }
.format {
  background: #e3ebff;
  color: #2254b9;
  text-align: center;
  padding: 11px 0;
  font-size: 11px;
  font-weight: 700;
  border-radius: var(--radius-sm);
}
.format[data-form=pdf] { color: #bc3333; background: #ffebeb; }
.format[data-form=pptx] { color: #b04d14; background: #ffede3; }
.format[data-form=txt], .format[data-form=md] { color: #336862; background: #dcf2ef; }
.name strong { display: block; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; font-weight: 600; }
.name small { display: block; margin-top: 4px; color: var(--c-text-2); }
.badge { background: #e1e9fa; color: #2054a7; }
.badge[data-state=indexed] { background: var(--c-success-soft); color: #087446; }
.badge[data-state=failed], .error { color: #b42318; background: var(--c-danger-soft); }
.remove { color: var(--c-danger); }
.error { padding: 12px; margin-top: 16px; border-radius: var(--radius); }
.empty { margin: 0; padding: 60px 20px; text-align: center; color: var(--c-text-2); overflow-wrap: anywhere; }
@container (max-width: 730px) {
  .panes { grid-template-columns: minmax(0, 1fr); }
  header { flex-wrap: wrap; }
  .item { gap: 6px; padding: 12px 8px; }
}
</style>
