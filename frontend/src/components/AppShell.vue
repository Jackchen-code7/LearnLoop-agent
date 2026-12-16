<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { getSummary } from '../api/platform'
import { health } from '../api/system'
import { groupNav } from '../plugin-host/registry'

/**
 * 平台外壳。
 *
 * 侧栏结构：三个平台页面 + 各插件组的功能入口。
 * 组入口**平铺显示，不加分组标题**：功能入口是平等的业务入口，不是"平台/插件"的层级分类。
 * 一组至多一个入口（后端加载器校验，前端兜底聚合），入口数量多时侧栏整体滚动。
 */
const route = useRoute()

const PLATFORM_NAV = [
  { path: '/home', label: '平台总览', icon: '⌂', note: '插件 · 契约 · 健康' },
  { path: '/tasks', label: '任务台', icon: '◎', note: '提交 · 进度 · 轨迹' },
  { path: '/settings', label: '设置', icon: '⚙', note: '插件设置 · 连通性' },
]

const info = ref(null)
const summary = ref(null)
const online = ref(null)

const backendTone = computed(() => {
  if (online.value === null) return 'pending'
  return online.value ? 'ok' : 'down'
})

const pluginCount = computed(() => summary.value?.plugins?.enabled ?? 0)

onMounted(async () => {
  try {
    info.value = await health()
    online.value = info.value?.status === 'ok'
  } catch {
    online.value = false
  }
  try {
    summary.value = await getSummary()
  } catch {
    summary.value = null
  }
})
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <div class="brand">
        <span class="logo">MK</span>
        <span class="brand-text">
          <strong>媒体知识化平台</strong>
          <small>MKAP · 插件化基础平台</small>
        </span>
      </div>

      <nav class="nav">
        <RouterLink
          v-for="item in PLATFORM_NAV"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: route.path === item.path }"
        >
          <span class="nav-icon">{{ item.icon }}</span>
          <span class="nav-copy">
            <span class="nav-label">{{ item.label }}</span>
            <span class="nav-note">{{ item.note }}</span>
          </span>
        </RouterLink>

        <div v-if="groupNav.length" class="nav-sep" />

        <RouterLink
          v-for="item in groupNav"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: route.path === item.path }"
        >
          <span class="nav-icon">{{ item.icon }}</span>
          <span class="nav-copy">
            <span class="nav-label">{{ item.label }}</span>
            <span class="nav-note">{{ item.note }}</span>
          </span>
        </RouterLink>
      </nav>

      <div class="side-foot">
        <div class="health" :data-tone="backendTone">
          <span class="dot" />
          <span v-if="online === null">连接后端…</span>
          <span v-else-if="online">后端已连接</span>
          <span v-else>后端未连接</span>
        </div>
        <div v-if="info" class="health-meta">
          <div>表 {{ info.checks?.database?.table_count ?? '—' }} 张</div>
          <div>插件 {{ pluginCount }} 个</div>
          <div>工具 {{ summary?.tools ?? '—' }} · 任务类型 {{ summary?.task_types ?? '—' }}</div>
        </div>
        <div v-else-if="online === false" class="health-meta">
          请先运行 <code>python app.py</code>
        </div>
      </div>
    </aside>

    <main class="main">
      <header class="topbar">
        <div class="title-block">
          <h1>{{ route.meta.title || '任务台' }}</h1>
          <p class="muted">
            <span v-if="route.meta.plugin">插件 <code>{{ route.meta.plugin }}</code> 提供 · </span>
            平台只提供契约与调度，功能全部来自插件
          </p>
        </div>
      </header>

      <div class="content">
        <RouterView />
      </div>
    </main>
  </div>
</template>

<style scoped>
.shell {
  display: grid;
  grid-template-columns: 232px 1fr;
  height: 100vh;
  overflow: hidden;   /* 整页不滚动：滚动只发生在侧栏与内容区各自内部 */
}

.sidebar {
  background: var(--c-side);
  color: var(--c-side-text);
  display: flex;
  flex-direction: column;
  padding: 18px 14px 14px;
  gap: 14px;
  height: 100%;
  overflow-y: auto;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 6px;
}
.logo {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, #3b82f6, #6366f1);
  color: #fff;
  font-weight: 700;
  font-size: 13px;
  letter-spacing: 0.5px;
}
.brand-text { display: flex; flex-direction: column; line-height: 1.25; }
.brand-text strong { color: #f1f5f9; font-size: 14px; }
.brand-text small { color: #64748b; font-size: 10.5px; letter-spacing: 0.8px; }

.nav { display: flex; flex-direction: column; gap: 3px; }
.nav-sep {
  height: 1px;
  margin: 8px 6px;
  background: rgba(148, 163, 184, 0.16);
}
.nav-group {
  font-size: 10.5px;
  letter-spacing: 1px;
  color: #475569;
  padding: 10px 10px 4px;
  text-transform: uppercase;
}
.nav-item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 9px 10px;
  border-radius: 8px;
  color: var(--c-side-text);
  transition: background 0.15s, color 0.15s;
}
.nav-item:hover { background: rgba(148, 163, 184, 0.12); color: #f8fafc; }
.nav-item.active { background: rgba(59, 130, 246, 0.18); color: #fff; }
.nav-icon { font-size: 14px; line-height: 1.5; opacity: 0.85; }
.nav-copy { display: flex; flex-direction: column; line-height: 1.3; }
.nav-label { font-size: 13.5px; }
.nav-note { font-size: 11px; color: #64748b; }
.nav-item.active .nav-note { color: #93b4f8; }

.side-foot {
  margin-top: auto;
  border-top: 1px solid rgba(148, 163, 184, 0.16);
  padding-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.health { display: flex; align-items: center; gap: 8px; font-size: 12.5px; }
.dot { width: 7px; height: 7px; border-radius: 50%; background: #64748b; }
.health[data-tone='ok'] .dot { background: #22c55e; box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.18); }
.health[data-tone='down'] .dot { background: #ef4444; box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.18); }
.health-meta { font-size: 11.5px; color: #64748b; line-height: 1.7; }
.health-meta code { color: #93b4f8; }

.main { display: flex; flex-direction: column; min-width: 0; height: 100%; overflow: hidden; }
.topbar {
  padding: 20px 26px 14px;
  border-bottom: 1px solid var(--c-border);
  background: var(--c-surface);
}
.title-block h1 { margin: 0; font-size: 19px; font-weight: 650; letter-spacing: 0.2px; }
.title-block p { margin: 4px 0 0; font-size: 12.5px; }

.content { flex: 1; min-height: 0; padding: 20px 26px 26px; overflow-y: auto; }
</style>
