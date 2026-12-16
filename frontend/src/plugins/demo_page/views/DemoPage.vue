<script setup>
import { ref } from 'vue'

import { get, post } from '../../../api/request'

/**
 * 示例页面：演示"前端插件可以独立存在"。
 *
 * 它调用的是**同一个插件后端**提供的接口（/api/plugins/demo.hello/*），
 * 但前端不需要知道后端是怎么装配的——契约就是"同 id 前缀的接口"。
 */
const ping = ref(null)
const echoText = ref('你好，插件')
const echoResult = ref(null)
const error = ref('')
const busy = ref(false)

async function doPing() {
  error.value = ''
  try {
    ping.value = await get('/plugins/demo.hello/ping')
  } catch (err) {
    error.value = err?.message || String(err)
  }
}

async function doEcho() {
  error.value = ''
  busy.value = true
  try {
    echoResult.value = await post('/plugins/demo.hello/echo', { text: echoText.value })
  } catch (err) {
    error.value = err?.message || String(err)
    echoResult.value = null
  } finally {
    busy.value = false
  }
}

doPing()
</script>

<template>
  <div class="page">
    <section class="card">
      <h2>这是一个插件页面</h2>
      <p class="muted">
        如果你能在侧栏"插件"分组里看到「示例页」，说明前端插件宿主工作正常：
        这条导航与路由都不是平台写死的，而是从
        <code>src/plugins/demo_page/manifest.js</code> 自动发现来的。
      </p>
    </section>

    <section class="card">
      <h2>调用插件自己的接口</h2>
      <p v-if="ping" class="muted small">
        后端返回：{{ ping.message }} · 工具 {{ (ping.tools || []).join(', ') }}
      </p>
      <p v-if="error" class="alert danger">{{ error }}</p>

      <div class="row">
        <input v-model="echoText" class="input" placeholder="输入要回显的文本" />
        <button class="btn btn-primary" :disabled="busy" @click="doEcho">回显</button>
      </div>

      <pre v-if="echoResult" class="result">{{ JSON.stringify(echoResult, null, 2) }}</pre>
    </section>
  </div>
</template>

<style scoped>
.page { display: flex; flex-direction: column; gap: 14px; max-width: 760px; }
.card { background: var(--c-surface); border: 1px solid var(--c-border); border-radius: 12px; padding: 16px 18px; }
h2 { margin: 0 0 8px; font-size: 14px; font-weight: 650; }
p { font-size: 13px; line-height: 1.7; }
.small { font-size: 12px; }
.row { display: flex; gap: 10px; margin-top: 10px; }
.input { flex: 1; padding: 8px 10px; border: 1px solid var(--c-border); border-radius: 8px; font-size: 13px; font-family: inherit; }
.result { margin: 10px 0 0; padding: 10px 12px; background: #f7f9fc; border-radius: 8px; font-size: 12px; overflow-x: auto; }
.alert { margin: 0; padding: 8px 12px; border-radius: 8px; font-size: 12.5px; }
.alert.danger { background: #fef2f2; color: #b91c1c; }
</style>
