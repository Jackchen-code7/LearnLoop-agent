<script setup>
import { computed } from 'vue'

import { useTaskStore } from '../stores/tasks'

const props = defineProps({
  state: { type: String, default: '' },
  size: { type: String, default: 'md' },
})

const store = useTaskStore()

// 状态文案与图标来自后端 /api/meta/states（NFR-M3：不在前端硬编码枚举）
const meta = computed(() => store.stateMeta.states?.[props.state] || {})
const label = computed(() => meta.value.text || props.state || '—')

const tone = computed(() => {
  switch (props.state) {
    case 'SUCCEEDED': return 'ok'
    case 'PARTIAL': return 'warn'
    case 'FAILED': return 'danger'
    case 'ABORTED': return 'muted'
    case 'RUNNING': return 'running'
    case 'WAITING_INPUT': return 'info'
    default: return 'muted'
  }
})
</script>

<template>
  <span class="badge status" :data-tone="tone" :data-size="size">
    <span class="pip" />
    {{ label }}
  </span>
</template>

<style scoped>
.status { font-weight: 500; }
.status[data-size='sm'] { font-size: 11.5px; padding: 1px 8px; }

.pip { width: 6px; height: 6px; border-radius: 50%; background: currentColor; opacity: 0.85; }

.status[data-tone='ok'] { background: var(--c-success-soft); color: #0b6b3a; }
.status[data-tone='warn'] { background: var(--c-warn-soft); color: #9a5b06; }
.status[data-tone='danger'] { background: var(--c-danger-soft); color: #b42318; }
.status[data-tone='muted'] { background: var(--c-surface-2); color: var(--c-text-2); }
.status[data-tone='info'] { background: var(--c-primary-soft); color: #1d4ed8; }
.status[data-tone='running'] { background: var(--c-primary-soft); color: #1d4ed8; }
.status[data-tone='running'] .pip { animation: pulse 1.2s ease-in-out infinite; }

@keyframes pulse {
  0%, 100% { opacity: 0.35; transform: scale(0.85); }
  50% { opacity: 1; transform: scale(1.15); }
}
</style>
