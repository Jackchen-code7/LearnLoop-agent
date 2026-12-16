<script setup>
import { computed, ref } from 'vue'

import { describeError } from '../../api/request'
import { getSettings } from '../../api/settings'

/**
 * 设置页插件面板（前端扩展点 E8）。
 *
 * 定位：**只读演示 + 现场验证**，不负责写配置。
 * 写配置永远走平台的白名单校验（PUT /api/settings），
 * 插件面板直接改 settings.json 是最常见的"配置绕过校验"错误。
 */
defineProps({
  plugin: { type: String, default: '' },
})

const values = ref({})
const error = ref('')
const loading = ref(false)

const demoValues = computed(() =>
  Object.fromEntries(Object.entries(values.value).filter(([key]) => key.startsWith('demo.'))),
)

async function refresh() {
  loading.value = true
  error.value = ''
  try {
    const data = await getSettings()
    values.value = data.values || {}
  } catch (err) {
    error.value = describeError(err)
  } finally {
    loading.value = false
  }
}

refresh()
</script>

<template>
  <div class="panel">
    <p class="muted small">
      面板由 <code>{{ plugin || 'demo.settings' }}</code> 提供，渲染位置由平台决定；
      下面显示的是后端当前生效的 <code>demo.*</code> 配置（只读）。
    </p>

    <p v-if="error" class="alert danger">{{ error }}</p>

    <table v-if="Object.keys(demoValues).length" class="table">
      <tbody>
        <tr v-for="(value, key) in demoValues" :key="key">
          <td class="key">{{ key }}</td>
          <td class="value">{{ JSON.stringify(value) }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted small">读不到 demo.* 配置：确认 demo.settings 插件已启用。</p>

    <button class="btn btn-ghost" :disabled="loading" @click="refresh">
      {{ loading ? '读取中…' : '重新读取' }}
    </button>
  </div>
</template>

<style scoped>
.panel { display: flex; flex-direction: column; gap: 10px; }
.small { font-size: 12px; margin: 0; }
.table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.table td { padding: 5px 8px; border-bottom: 1px solid var(--c-border); }
.key { font-family: Consolas, monospace; color: #475569; width: 200px; }
.value { font-family: Consolas, monospace; }
.alert { margin: 0; padding: 8px 12px; border-radius: 8px; font-size: 12.5px; }
.alert.danger { background: #fef2f2; color: #b91c1c; }
.btn { align-self: flex-start; }
</style>
