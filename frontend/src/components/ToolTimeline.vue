<script setup>
import { computed } from 'vue'

const props = defineProps({
  events: { type: Array, default: () => [] },
})

// 工具名的展示文案。**平台不做中文映射**：工具是插件定义的，
// 名字本身就是契约的一部分；需要友好名称的插件应在 ToolSpec.description
// 里写清楚用途（前端与模型读的是同一份描述）。
function label(tool) {
  return tool || '(未知工具)'
}

function formatMs(ms) {
  if (ms === undefined || ms === null) return ''
  if (ms < 1000) return `${ms} ms`
  return `${(ms / 1000).toFixed(1)} s`
}

const hasEvents = computed(() => props.events.length > 0)
</script>

<template>
  <div class="timeline">
    <div v-if="!hasEvents" class="empty">
      <p>提交任务后，这里会实时显示 Agent 的每一步决策与工具执行结果。</p>
    </div>

    <template v-else>
      <div
        v-for="(item, index) in events"
        :key="item.id || `${item.kind}-${index}`"
        class="entry"
        :data-kind="item.kind"
      >
        <!-- 计划 / 提示：一条窄信息 -->
        <div v-if="item.kind === 'plan' || item.kind === 'notice'" class="notice" :data-tone="item.tone || 'muted'">
          <span class="notice-dot" />
          <span>{{ item.text }}</span>
        </div>

        <!-- 工具卡片 -->
        <article v-else-if="item.kind === 'tool'" class="tool-card" :data-status="item.status">
          <header class="tool-head">
            <span class="tool-index">#{{ item.seq }}</span>
            <span class="tool-name">{{ label(item.tool) }}</span>
            <span class="spacer" />
            <span v-if="item.status === 'running'" class="tool-state running">执行中…</span>
            <span v-else-if="item.status === 'ok'" class="tool-state ok">完成 · {{ formatMs(item.durationMs) }}</span>
            <span v-else class="tool-state failed">失败 · {{ formatMs(item.durationMs) }}</span>
          </header>

          <p v-if="item.reason" class="tool-reason">{{ item.reason }}</p>

          <pre v-if="item.args && Object.keys(item.args).length" class="tool-args">{{ JSON.stringify(item.args, null, 1) }}</pre>

          <div v-if="item.result" class="tool-result">
            <span class="result-label">输出</span>
            <span class="result-text">{{ item.result }}</span>
          </div>
          <div v-if="item.error" class="tool-error">{{ item.error }}</div>
        </article>

        <!-- 结束条 -->
        <div v-else-if="item.kind === 'done'" class="done" :data-state="item.state">
          <strong>任务结束</strong>
          <span>{{ item.text }}</span>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.timeline { display: flex; flex-direction: column; gap: 10px; }

.empty {
  border: 1px dashed var(--c-border-strong);
  border-radius: var(--radius);
  padding: 26px 18px;
  text-align: center;
  color: var(--c-muted);
  font-size: 13px;
  background: var(--c-surface-2);
}
.empty p { margin: 0; }

.notice {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--c-text-2);
  padding: 2px 2px;
}
.notice-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--c-border-strong); }
.notice[data-tone='warn'] { color: #9a5b06; }
.notice[data-tone='warn'] .notice-dot { background: var(--c-warn); }

.tool-card {
  border: 1px solid var(--c-border);
  border-radius: var(--radius);
  background: var(--c-surface);
  padding: 11px 13px;
  box-shadow: var(--shadow-sm);
  border-left: 3px solid var(--c-border-strong);
}
.tool-card[data-status='running'] { border-left-color: var(--c-primary); }
.tool-card[data-status='ok'] { border-left-color: var(--c-success); }
.tool-card[data-status='failed'] { border-left-color: var(--c-danger); }

.tool-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tool-index { font-family: var(--mono); font-size: 11.5px; color: var(--c-muted); }
.tool-name { font-weight: 600; font-size: 13.5px; }
.tool-raw { color: var(--c-muted); }
.tool-state { font-size: 12px; }
.tool-state.ok { color: #0b6b3a; }
.tool-state.failed { color: #b42318; }
.tool-state.running { color: #1d4ed8; }

.tool-reason { margin: 6px 0 0; font-size: 12.5px; color: var(--c-text-2); }

.tool-args {
  margin: 8px 0 0;
  padding: 7px 9px;
  background: var(--c-surface-2);
  border-radius: 7px;
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--c-text-2);
  overflow-x: auto;
}

.tool-result {
  margin-top: 8px;
  display: flex;
  gap: 8px;
  align-items: baseline;
  font-size: 12.5px;
}
.result-label {
  flex: none;
  font-size: 11px;
  color: var(--c-muted);
  border: 1px solid var(--c-border);
  border-radius: 5px;
  padding: 0 6px;
}
.result-text { color: var(--c-text-2); word-break: break-word; }

.tool-error {
  margin-top: 8px;
  font-size: 12.5px;
  color: #b42318;
  background: var(--c-danger-soft);
  border-radius: 7px;
  padding: 6px 9px;
}

.done {
  display: flex;
  gap: 8px;
  align-items: baseline;
  padding: 10px 13px;
  border-radius: var(--radius);
  font-size: 13px;
  border: 1px solid var(--c-border);
  background: var(--c-surface-2);
}
.done[data-state='SUCCEEDED'] { background: var(--c-success-soft); border-color: #b7e4c7; color: #0b6b3a; }
.done[data-state='PARTIAL'] { background: var(--c-warn-soft); border-color: #f3d9a4; color: #9a5b06; }
.done[data-state='FAILED'] { background: var(--c-danger-soft); border-color: #f5c2c0; color: #b42318; }
</style>
