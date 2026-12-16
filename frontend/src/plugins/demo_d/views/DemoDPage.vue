<script setup>
import { onMounted, ref } from 'vue'

import { get } from '../../../api/request'

/**
 * 依赖链演示界面。
 *
 * 页面读取后端 /api/platform/groups 的实时分组视图，展示本组四个成员的加载状态。
 * 这是"界面由组入口提供"的直接证据：入口插件负责呈现整个组的状态，
 * 组内部件不需要也不应该各自开页面。
 */
const group = ref(null)
const error = ref('')
const loading = ref(false)

const REQUIRED = ['demo.b', 'demo.c', 'demo.d', 'demo.e']

const chain = [
  { from: 'demo.b', to: 'demo.c', note: '链底层 → 中间层' },
  { from: 'demo.c', to: 'demo.d', note: '中间层 → 组入口' },
  { from: 'demo.e', to: 'demo.d', note: '旁路依赖 → 组入口' },
]

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await get('/platform/groups')
    const items = data.items || []
    group.value = items.find((item) => item.key === 'demo_chain') || null
  } catch (err) {
    error.value = err?.message || String(err)
  } finally {
    loading.value = false
  }
}

function stateOf(pluginId) {
  const member = (group.value?.members || []).find((m) => m.id === pluginId)
  return member ? member.state : 'unknown'
}

onMounted(load)
</script>

<template>
  <div class="page">
    <p v-if="error" class="alert">{{ error }}</p>

    <section class="card">
      <div class="card-head">
        <h2>依赖链演示</h2>
        <span class="tag">组 demo_chain · 入口 demo.d</span>
        <button class="btn btn-ghost" :disabled="loading" @click="load">刷新</button>
      </div>
      <p class="muted">
        本界面由组入口插件 <code>demo.d</code> 提供。同组的
        <code>demo.b</code>、<code>demo.c</code>、<code>demo.e</code> 不提供界面，
        它们作为前置依赖被加载。
      </p>
    </section>

    <section class="card">
      <h2>组成员与加载状态</h2>
      <table class="table">
        <thead>
          <tr>
            <th>插件</th>
            <th>角色</th>
            <th>状态</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="pid in REQUIRED" :key="pid">
            <td><code>{{ pid }}</code></td>
            <td>{{ pid === 'demo.d' ? '组入口（提供本界面）' : '前置依赖' }}</td>
            <td>
              <span class="badge" :data-tone="stateOf(pid) === 'enabled' ? 'ok' : 'danger'">
                {{ stateOf(pid) }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="!group" class="muted small">未读取到分组视图：确认后端已启动且 demo_chain 组已加载。</p>
    </section>

    <section class="card">
      <h2>依赖关系</h2>
      <ul class="list">
        <li v-for="edge in chain" :key="`${edge.from}-${edge.to}`">
          <code>{{ edge.from }}</code> → <code>{{ edge.to }}</code>
          <span class="muted small">{{ edge.note }}</span>
        </li>
      </ul>
    </section>

    <section class="card">
      <h2>组规则</h2>
      <ul class="list">
        <li>一组至多一个成员声明 <code>frontend_entry: True</code>，即至多一个侧栏入口。</li>
        <li>组内非入口成员必须位于入口插件的依赖闭包内，否则加载器拒绝该成员。</li>
        <li>组内没有入口是合法的（纯能力组），此时不产生侧栏入口。</li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.page { display: flex; flex-direction: column; gap: 14px; max-width: 860px; }
.card {
  background: var(--c-surface);
  border: 1px solid var(--c-border);
  border-radius: var(--radius);
  padding: 16px 18px;
}
.card-head { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; flex-wrap: wrap; }
.card-head .btn { margin-left: auto; }
h2 { margin: 0 0 8px; font-size: 14px; font-weight: 650; }
p { font-size: 13px; line-height: 1.75; margin: 0 0 8px; }
.tag { font-size: 11px; padding: 1px 8px; border-radius: 6px; background: #eef2ff; color: #4338ca; }
.table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.table th,
.table td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--c-border); }
.table th { color: var(--c-muted); font-weight: 500; font-size: 11.5px; }
.list { margin: 0; padding-left: 20px; font-size: 13px; line-height: 1.9; }
.badge { font-size: 11px; padding: 1px 8px; border-radius: 999px; background: #f1f5f9; }
.badge[data-tone='ok'] { background: #dcfce7; color: #15803d; }
.badge[data-tone='danger'] { background: #fee2e2; color: #b91c1c; }
.alert { margin: 0; padding: 10px 14px; border-radius: 10px; background: #fef2f2; color: #b91c1c; font-size: 13px; }
.small { font-size: 11.5px; }
code { font-family: var(--mono); font-size: 12px; }
</style>
