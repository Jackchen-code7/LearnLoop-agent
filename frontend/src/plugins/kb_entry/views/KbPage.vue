<script setup>
import { onMounted, ref } from 'vue'

import { describeError, get, post } from '../../../api/request'

/**
 * 知识库页面（组 kb 的入口界面）：检索 / 问答 / 浏览 / 状态 四个区块。
 *
 * 所有数据都走 kb.entry 的接口（/api/plugins/kb.entry）；无覆盖、空结果、
 * 模型未配置等状态都如实展示，不自动重试、不隐藏错误。
 */
const API = '/plugins/kb.entry'

// ---- 检索 ----
const searchQuery = ref('')
const searchLoading = ref(false)
const searchError = ref('')
const searchHits = ref([])
const searchDone = ref(false)

async function runSearch() {
  const q = searchQuery.value.trim()
  if (!q) {
    searchError.value = '请输入检索问题'
    searchHits.value = []
    searchDone.value = false
    return
  }
  searchLoading.value = true
  searchError.value = ''
  searchDone.value = false
  try {
    const data = await post(`${API}/search`, { query: q })
    searchHits.value = data.hits || []
    searchDone.value = true
  } catch (err) {
    searchError.value = describeError(err)
    searchHits.value = []
  } finally {
    searchLoading.value = false
  }
}

// ---- 问答 ----
const askQuestion = ref('')
const askLoading = ref(false)
const askError = ref('')
const askResult = ref(null)

async function runAsk() {
  const q = askQuestion.value.trim()
  if (!q) {
    askError.value = '请输入要提问的问题'
    askResult.value = null
    return
  }
  askLoading.value = true
  askError.value = ''
  askResult.value = null
  try {
    askResult.value = await post(`${API}/ask`, { question: q })
  } catch (err) {
    askError.value = describeError(err)
  } finally {
    askLoading.value = false
  }
}

// ---- 浏览 ----
const browseLimit = 10
const browseItems = ref([])
const browseTotal = ref(0)
const browseOffset = ref(0)
const browseSourceType = ref('')
const browseSourceRef = ref('')
const browseLoading = ref(false)
const browseError = ref('')
const detail = ref(null)
const detailError = ref('')

async function loadItems(reset = false) {
  if (reset) browseOffset.value = 0
  browseLoading.value = true
  browseError.value = ''
  try {
    const data = await get(`${API}/items`, {
      query: {
        limit: browseLimit,
        offset: browseOffset.value,
        source_type: browseSourceType.value || undefined,
        source_ref: browseSourceRef.value.trim() || undefined,
      },
    })
    browseItems.value = data.items || []
    browseTotal.value = data.total || 0
  } catch (err) {
    browseError.value = describeError(err)
    browseItems.value = []
    browseTotal.value = 0
  } finally {
    browseLoading.value = false
  }
}

function filterItems() {
  detail.value = null
  detailError.value = ''
  loadItems(true)
}

function prevPage() {
  if (browseOffset.value <= 0 || browseLoading.value) return
  browseOffset.value = Math.max(0, browseOffset.value - browseLimit)
  loadItems()
}

function nextPage() {
  if (browseLoading.value) return
  if (browseOffset.value + browseLimit >= browseTotal.value) return
  browseOffset.value += browseLimit
  loadItems()
}

async function openDetail(item) {
  detailError.value = ''
  try {
    detail.value = await get(`${API}/items/${item.id}`)
  } catch (err) {
    detailError.value = describeError(err)
    detail.value = null
  }
}

// ---- 状态 ----
const stats = ref(null)
const statsError = ref('')
const reindexLoading = ref(false)
const reindexNote = ref('')
const reindexError = ref('')

async function loadStats() {
  statsError.value = ''
  try {
    stats.value = await get(`${API}/stats`)
  } catch (err) {
    statsError.value = describeError(err)
    stats.value = null
  }
}

async function runReindex() {
  if (reindexLoading.value) return
  reindexLoading.value = true
  reindexNote.value = ''
  reindexError.value = ''
  try {
    const data = await post(`${API}/reindex`, {})
    reindexNote.value = `重建完成：写入 ${data.indexed} 条向量，维度 ${data.dim}`
    await loadStats()
  } catch (err) {
    reindexError.value = describeError(err)
  } finally {
    reindexLoading.value = false
  }
}

function refreshAll() {
  loadItems(true)
  loadStats()
}

function fmtScore(score) {
  return typeof score === 'number' ? score.toFixed(4) : '—'
}

function snippet(text) {
  const value = String(text || '')
  return value.length > 72 ? `${value.slice(0, 72)}…` : value
}

/**
 * 联网来源识别（W1 契约 1.1 来源约定）：provenance 含 `#url=` 片段时，
 * 取第一个 `#url=` 之后到末尾的全部内容作为 URL（允许 URL 内带 ? & = #）。
 */
function webUrl(provenance) {
  const text = String(provenance || '')
  const marker = '#url='
  const idx = text.indexOf(marker)
  if (idx < 0) return ''
  return text.slice(idx + marker.length).trim()
}

/** 只把 http/https URL 渲染成可点击链接，其他协议按纯文本显示。 */
function isHttpUrl(url) {
  return /^https?:\/\//i.test(String(url || ''))
}

onMounted(refreshAll)
</script>

<template>
  <div class="kb-page">
    <section class="card">
      <div class="card-head">
        <h2>知识库</h2>
        <span class="tag">组 kb · 入口 kb.entry</span>
        <button class="btn btn-sm" @click="refreshAll">刷新</button>
      </div>
      <p class="muted small">
        检索、问答、浏览与状态共享同一知识库。内容由资料摄入 / 视频知识化工作包通过
        <code>kb_ingest_chunks</code> 写入；向量模型未配置时浏览与统计仍可用，检索/问答会给出可读错误。
      </p>
    </section>

    <div class="grid">
      <!-- 检索 -->
      <section class="card">
        <h2>检索</h2>
        <div class="row">
          <input
            v-model="searchQuery"
            class="input"
            placeholder="输入问题，如：苹果是什么？"
            @keyup.enter="runSearch"
          />
          <button class="btn btn-primary" :disabled="searchLoading" @click="runSearch">
            {{ searchLoading ? '检索中…' : '检索' }}
          </button>
        </div>
        <p v-if="searchError" class="alert">{{ searchError }}</p>
        <div v-if="searchDone && !searchHits.length" class="empty">
          未找到相关条目。请尝试换关键词，或先通过资料摄入写入内容。
        </div>
        <ul v-if="searchHits.length" class="hit-list">
          <li v-for="hit in searchHits" :key="hit.item_id" class="hit">
            <div class="hit-head">
              <span class="badge score">{{ fmtScore(hit.score) }}</span>
              <code class="mono">{{ hit.provenance }}</code>
              <span class="tag">{{ hit.source_type }}</span>
              <span v-if="webUrl(hit.provenance)" class="tag web-tag">来源：联网搜索</span>
            </div>
            <p class="hit-text">{{ hit.text }}</p>
            <p v-if="webUrl(hit.provenance)" class="source-web small">
              <span class="muted">URL：</span>
              <a
                v-if="isHttpUrl(webUrl(hit.provenance))"
                :href="webUrl(hit.provenance)"
                target="_blank"
                rel="noopener noreferrer"
              >{{ webUrl(hit.provenance) }}</a>
              <span v-else class="mono">{{ webUrl(hit.provenance) }}</span>
            </p>
            <p class="muted small">出处：{{ hit.source_ref }} · 条目 {{ hit.item_id }}</p>
          </li>
        </ul>
      </section>

      <!-- 问答 -->
      <section class="card">
        <h2>问答</h2>
        <div class="row">
          <input
            v-model="askQuestion"
            class="input"
            placeholder="输入问题（基于知识库内容回答并给出引用）"
            @keyup.enter="runAsk"
          />
          <button class="btn btn-primary" :disabled="askLoading" @click="runAsk">
            {{ askLoading ? '回答中…' : '提问' }}
          </button>
        </div>
        <p v-if="askError" class="alert">{{ askError }}</p>
        <div v-if="askResult" class="answer-box">
          <p v-if="!askResult.covered" class="alert warn">
            知识库暂无覆盖<span v-if="askResult.reason">（{{ askResult.reason }}）</span>
          </p>
          <p class="answer-text">{{ askResult.answer }}</p>
          <div v-if="askResult.citations && askResult.citations.length">
            <p class="muted small">引用列表</p>
            <ul class="cite-list">
              <li v-for="(cite, idx) in askResult.citations" :key="cite.item_id">
                <span class="cite-idx">[{{ idx + 1 }}]</span>
                <code class="mono">{{ cite.provenance }}</code>
                <span class="muted small">条目 {{ cite.item_id }}</span>
                <span v-if="webUrl(cite.provenance)" class="tag web-tag">来源：联网搜索</span>
                <a
                  v-if="webUrl(cite.provenance) && isHttpUrl(webUrl(cite.provenance))"
                  :href="webUrl(cite.provenance)"
                  target="_blank"
                  rel="noopener noreferrer"
                >{{ webUrl(cite.provenance) }}</a>
                <span v-else-if="webUrl(cite.provenance)" class="mono">{{ webUrl(cite.provenance) }}</span>
              </li>
            </ul>
          </div>
          <p v-else class="muted small">无引用</p>
        </div>
      </section>
    </div>

    <div class="grid">
      <!-- 浏览 -->
      <section class="card">
        <h2>浏览</h2>
        <div class="row">
          <select v-model="browseSourceType" class="input select" @change="filterItems">
            <option value="">全部来源类型</option>
            <option value="document">document</option>
            <option value="video">video</option>
            <option value="other">other</option>
          </select>
          <input
            v-model="browseSourceRef"
            class="input"
            placeholder="按来源标识过滤（source_ref）"
            @keyup.enter="filterItems"
          />
          <button class="btn" @click="filterItems">筛选</button>
        </div>
        <p v-if="browseError" class="alert">{{ browseError }}</p>
        <table v-if="browseItems.length" class="table">
          <thead>
            <tr>
              <th>内容</th>
              <th>出处</th>
              <th>类型</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in browseItems"
              :key="item.id"
              class="clickable"
              :class="{ selected: detail && detail.id === item.id }"
              @click="openDetail(item)"
            >
              <td class="clip">{{ snippet(item.text) }}</td>
              <td>
                <code class="mono">{{ item.provenance }}</code>
                <div v-if="webUrl(item.provenance)" class="source-web small">
                  <span class="tag web-tag">来源：联网搜索</span>
                  <a
                    v-if="isHttpUrl(webUrl(item.provenance))"
                    :href="webUrl(item.provenance)"
                    target="_blank"
                    rel="noopener noreferrer"
                  >{{ webUrl(item.provenance) }}</a>
                  <span v-else class="mono">{{ webUrl(item.provenance) }}</span>
                </div>
              </td>
              <td>{{ item.source_type }}</td>
            </tr>
          </tbody>
        </table>
        <div v-else-if="!browseLoading" class="empty">
          暂无条目。写入资料后这里会出现知识条目。
        </div>
        <div class="row pager">
          <span class="muted small">
            共 {{ browseTotal }} 条，当前第
            {{ browseItems.length ? browseOffset + 1 : 0 }}–{{ browseOffset + browseItems.length }} 条
          </span>
          <button class="btn btn-sm" :disabled="browseOffset <= 0 || browseLoading" @click="prevPage">上一页</button>
          <button
            class="btn btn-sm"
            :disabled="browseOffset + browseLimit >= browseTotal || browseLoading"
            @click="nextPage"
          >下一页</button>
        </div>
        <p v-if="detailError" class="alert">{{ detailError }}</p>
        <div v-if="detail" class="detail">
          <h3>条目详情</h3>
          <p class="hit-text">{{ detail.text }}</p>
          <dl class="meta">
            <dt>出处</dt>
            <dd><code class="mono">{{ detail.provenance }}</code></dd>
            <dt>来源</dt>
            <dd>{{ detail.source_ref }}（{{ detail.source_type }}）</dd>
            <template v-if="webUrl(detail.provenance)">
              <dt>联网来源</dt>
              <dd>
                <span class="tag web-tag">来源：联网搜索</span>
                <a
                  v-if="isHttpUrl(webUrl(detail.provenance))"
                  :href="webUrl(detail.provenance)"
                  target="_blank"
                  rel="noopener noreferrer"
                >{{ webUrl(detail.provenance) }}</a>
                <span v-else class="mono">{{ webUrl(detail.provenance) }}</span>
              </dd>
            </template>
            <dt>创建时间</dt>
            <dd>{{ detail.created_at || '—' }}</dd>
            <dt>条目 ID</dt>
            <dd><code class="mono">{{ detail.id }}</code></dd>
          </dl>
        </div>
      </section>

      <!-- 状态 -->
      <section class="card">
        <h2>状态</h2>
        <p v-if="statsError" class="alert">{{ statsError }}</p>
        <dl v-if="stats" class="meta">
          <dt>条目数</dt>
          <dd>{{ stats.items }}</dd>
          <dt>向量数</dt>
          <dd>{{ stats.embeddings }}</dd>
          <dt>向量维数</dt>
          <dd>{{ stats.dim || '—' }}</dd>
          <dt>最近索引时间</dt>
          <dd>{{ stats.last_indexed_at || '尚未建立索引' }}</dd>
        </dl>
        <p v-else-if="!statsError" class="muted small">正在读取状态…</p>
        <div class="row">
          <button class="btn btn-primary" :disabled="reindexLoading" @click="runReindex">
            {{ reindexLoading ? '重建中…' : '重建索引' }}
          </button>
          <span class="muted small">重新编码全部条目并覆盖向量；缺失或维度不符的向量会被补齐。</span>
        </div>
        <p v-if="reindexNote" class="alert ok">{{ reindexNote }}</p>
        <p v-if="reindexError" class="alert">{{ reindexError }}</p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.kb-page { display: flex; flex-direction: column; gap: 14px; max-width: 1180px; }
.card {
  background: var(--c-surface);
  border: 1px solid var(--c-border);
  border-radius: var(--radius);
  padding: 16px 18px;
}
.card-head { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; flex-wrap: wrap; }
.card-head .btn { margin-left: auto; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 14px; align-items: start; }
h2 { margin: 0 0 10px; font-size: 14px; font-weight: 650; }
h3 { margin: 0 0 8px; font-size: 13px; font-weight: 650; }
p { font-size: 13px; line-height: 1.75; margin: 0 0 8px; }
.row { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }
.tag { font-size: 11px; padding: 1px 8px; border-radius: 6px; background: #eef2ff; color: #4338ca; }
.tag.web-tag { background: #e0f2fe; color: #0369a1; }
.source-web { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin: 0 0 6px; }
.source-web a { color: var(--c-primary); word-break: break-all; text-decoration: underline; }
.cite-list a { color: var(--c-primary); word-break: break-all; text-decoration: underline; }
.meta a { color: var(--c-primary); word-break: break-all; text-decoration: underline; }
.input {
  flex: 1; min-width: 160px; padding: 7px 10px;
  border: 1px solid var(--c-border-strong); border-radius: var(--radius-sm);
  font-size: 13px; font-family: inherit; background: var(--c-surface); color: var(--c-text);
}
.input:focus { outline: 2px solid var(--c-primary-soft); border-color: var(--c-primary); }
.select { flex: 0 0 auto; min-width: 130px; }
.empty {
  padding: 12px 14px; border-radius: 8px; background: var(--c-warn-soft);
  color: var(--c-warn); font-size: 12.5px;
}
.alert {
  margin: 0 0 8px; padding: 9px 12px; border-radius: 8px;
  background: var(--c-danger-soft); color: var(--c-danger); font-size: 12.5px;
}
.alert.warn { background: var(--c-warn-soft); color: var(--c-warn); font-weight: 600; }
.alert.ok { background: var(--c-success-soft); color: var(--c-success); }
.hit-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.hit {
  padding: 10px 12px; border: 1px solid var(--c-border);
  border-radius: 8px; background: #fafbfc;
}
.hit-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 6px; }
.badge.score {
  font-size: 11px; padding: 1px 8px; border-radius: 999px;
  background: var(--c-success-soft); color: var(--c-success); font-variant-numeric: tabular-nums;
}
.hit-text { white-space: pre-wrap; word-break: break-word; margin: 0 0 4px; }
.answer-box {
  padding: 10px 12px; border: 1px solid var(--c-border);
  border-radius: 8px; background: #fafbfc;
}
.answer-text { white-space: pre-wrap; word-break: break-word; }
.cite-list { list-style: none; margin: 0 0 6px; padding: 0; display: flex; flex-direction: column; gap: 4px; }
.cite-list li { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.cite-idx { font-weight: 650; color: var(--c-primary); }
.table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.table th, .table td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--c-border); }
.table th { color: var(--c-muted); font-weight: 500; font-size: 11.5px; }
.clickable { cursor: pointer; }
.clickable:hover { background: #f3f6fb; }
.clickable.selected { background: var(--c-primary-soft); }
.clip { max-width: 260px; }
.pager { margin-top: 8px; margin-bottom: 0; }
.detail { margin-top: 10px; padding: 12px; border: 1px dashed var(--c-border-strong); border-radius: 8px; }
.meta { display: grid; grid-template-columns: 90px 1fr; gap: 4px 10px; margin: 0 0 8px; font-size: 12.5px; }
.meta dt { color: var(--c-muted); }
.meta dd { margin: 0; word-break: break-all; }
code { font-family: var(--mono); font-size: 12px; }
.small { font-size: 11.5px; }
.muted { color: var(--c-muted); }
</style>
