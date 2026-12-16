<script setup>
import { computed, onMounted, ref } from 'vue'

import { getContracts, getPlugins, getSummary } from '../api/platform'
import { describeError } from '../api/request'
import pluginRegistry from '../plugin-host/registry'

/**
 * 平台总览：这一页回答三个问题
 *   1. 现在有哪些插件？谁启用、谁失败、为什么？
 *   2. 平台对外承诺了哪些扩展点？
 *   3. 注册表里现在有多少工具/任务/设置组？
 *
 * 演示与验收都会从这一页开始看，所以"失败原因"必须原样展示，
 * 不能折叠成一句"加载失败"。
 */
const summary = ref(null)
const report = ref(null)
const contracts = ref(null)
const error = ref('')
const loading = ref(false)

const STATE_TONE = {
  enabled: 'ok',
  disabled: 'muted',
  failed: 'danger',
  overridden: 'warn',
}

const plugins = computed(() => report.value?.plugins || [])

/**
 * 插件页面的入口。
 *
 * 侧栏不列插件页面（它们是功能入口，不是平台导航），因此在这里给"有前端路由"的插件
 * 一个「打开」链接。路由表来自前端注册表，不写死路径——插件新增页面不需要改本文件。
 */
function pluginRoute(pluginId) {
  const hit = pluginRegistry.find((item) => item.id === pluginId)
  return hit && hit.routes.length ? hit.routes[0].path : ''
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [s, p, c] = await Promise.all([getSummary(), getPlugins(), getContracts()])
    summary.value = s
    report.value = p
    contracts.value = c
  } catch (err) {
    error.value = describeError(err)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page">
    <p v-if="error" class="alert danger">{{ error }}</p>

    <section class="stats">
      <div class="stat card">
        <span class="stat-label">平台版本</span>
        <strong>{{ summary?.version || '—' }}</strong>
        <small>{{ summary?.platform || '' }}</small>
      </div>
      <div class="stat card">
        <span class="stat-label">已启用插件</span>
        <strong>{{ summary?.plugins?.enabled ?? '—' }}</strong>
        <small>共 {{ summary?.plugins?.total ?? 0 }} 个目录</small>
      </div>
      <div class="stat card">
        <span class="stat-label">工具 / 任务类型</span>
        <strong>{{ summary?.tools ?? '—' }} / {{ summary?.task_types ?? '—' }}</strong>
        <small>注册表实时统计</small>
      </div>
      <div class="stat card">
        <span class="stat-label">设置组 / 接口</span>
        <strong>{{ summary?.settings_groups ?? '—' }} / {{ summary?.blueprints ?? '—' }}</strong>
        <small>分组由插件声明</small>
      </div>
    </section>

    <section class="card">
      <div class="card-head">
        <h2 class="section-title">插件加载结果</h2>
        <span class="muted">目录：<code>{{ report?.root || '—' }}</code></span>
        <button class="btn btn-ghost" :disabled="loading" @click="load">刷新</button>
      </div>

      <table v-if="plugins.length" class="table">
        <thead>
          <tr>
            <th>状态</th>
            <th>插件</th>
            <th>组</th>
            <th>版本</th>
            <th>归属</th>
            <th>提供</th>
            <th>说明</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in plugins" :key="item.id">
            <td>
              <span class="badge" :data-tone="STATE_TONE[item.state] || 'muted'">{{ item.state }}</span>
            </td>
            <td>
              <strong>{{ item.title }}</strong>
              <div class="muted small">{{ item.id }}</div>
              <RouterLink v-if="pluginRoute(item.id)" class="open-link" :to="pluginRoute(item.id)">
                打开页面 →
              </RouterLink>
            </td>
            <td class="mono">{{ item.group }}</td>
            <td class="mono">{{ item.version }}</td>
            <td>{{ item.owner || '未署名' }}</td>
            <td class="small">
              <span v-for="(count, key) in item.provides" :key="key" class="chip">{{ key }} {{ count }}</span>
              <span v-if="!Object.keys(item.provides).length" class="muted">—</span>
            </td>
            <td class="small reason">{{ item.reason || '—' }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="muted empty">还没有任何插件。把插件目录放进 backend/plugins/ 后重启后端。</p>
    </section>

    <section v-if="contracts" class="card">
      <div class="card-head">
        <h2 class="section-title">扩展点目录</h2>
        <span class="muted">平台对插件的承诺，全在这里</span>
      </div>
      <div class="points">
        <span v-for="point in contracts.extension_points" :key="point" class="chip">{{ point }}</span>
      </div>

      <div class="two-col">
        <div>
          <h3>工具（{{ contracts.tools.length }}）</h3>
          <ul class="list">
            <li v-for="tool in contracts.tools" :key="tool.name">
              <code>{{ tool.name }}</code>
              <span class="muted small">{{ tool.owner }}</span>
              <p class="muted small">{{ tool.description }}</p>
            </li>
            <li v-if="!contracts.tools.length" class="muted">无</li>
          </ul>
        </div>
        <div>
          <h3>任务类型（{{ contracts.task_types.length }}）</h3>
          <ul class="list">
            <li v-for="t in contracts.task_types" :key="t.code">
              <code>{{ t.code }}</code>
              <span class="muted small">{{ t.owner }}</span>
              <p class="muted small">{{ t.title }} · {{ t.description }}</p>
            </li>
            <li v-if="!contracts.task_types.length" class="muted">无</li>
          </ul>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.page { display: flex; flex-direction: column; gap: 14px; }

.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.stat { display: flex; flex-direction: column; gap: 2px; }
.stat-label { font-size: 11.5px; color: var(--c-muted); }
.stat strong { font-size: 20px; font-weight: 650; }
.stat small { font-size: 11.5px; color: var(--c-muted); }

.card { background: var(--c-surface); border: 1px solid var(--c-border); border-radius: 12px; padding: 16px 18px; }
.card-head { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; }
.section-title { margin: 0; font-size: 14px; font-weight: 650; }
.card-head .btn { margin-left: auto; }

.table { width: 100%; border-collapse: collapse; font-size: 13px; }
.table th, .table td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--c-border); vertical-align: top; }
.table th { font-size: 11.5px; color: var(--c-muted); font-weight: 500; }
.reason { max-width: 320px; color: #b45309; }

.badge { font-size: 11px; padding: 2px 8px; border-radius: 999px; background: #f1f5f9; color: #475569; }
.badge[data-tone='ok'] { background: #dcfce7; color: #15803d; }
.badge[data-tone='danger'] { background: #fee2e2; color: #b91c1c; }
.badge[data-tone='warn'] { background: #fef3c7; color: #b45309; }

.chip { display: inline-block; font-size: 11px; padding: 2px 8px; border-radius: 6px; background: #eef2ff; color: #4338ca; margin: 0 4px 4px 0; }
.points { margin-bottom: 14px; }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
.two-col h3 { margin: 0 0 8px; font-size: 12.5px; color: var(--c-muted); font-weight: 600; }
.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.list code { font-size: 12px; }
.list p { margin: 2px 0 0; }
.small { font-size: 11.5px; }
.open-link {
  display: inline-block;
  margin-top: 4px;
  font-size: 11.5px;
  color: var(--c-primary);
}
.open-link:hover { text-decoration: underline; }
.mono { font-family: var(--font-mono, Consolas, monospace); }
.empty { margin: 0; }
.alert { margin: 0; padding: 10px 14px; border-radius: 10px; font-size: 13px; }
.alert.danger { background: #fef2f2; color: #b91c1c; }

@media (max-width: 1100px) {
  .stats { grid-template-columns: repeat(2, 1fr); }
  .two-col { grid-template-columns: 1fr; }
}
</style>
