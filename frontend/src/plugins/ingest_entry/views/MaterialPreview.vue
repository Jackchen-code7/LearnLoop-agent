<script setup>
import { computed, ref } from 'vue'

const props = defineProps({ material: { type: Object, required: true } })
const position = ref(0)
const current = computed(() => props.material.chunks[position.value])
const hints = {
  INGEST_FILE_MISSING: '请重新选择并上传原文件。',
  INGEST_UNSUPPORTED_FORM: '请在设置页启用这种格式，或转换文件后重新上传。',
  INGEST_EMPTY_CONTENT: '请上传含文字的文档。扫描件请先进行文字识别。',
  INGEST_PARSE_FAILED: '请检查文件能否打开、是否加密，以及对应的解析库是否已安装。',
  INGEST_CHUNK_FAILED: '请检查资料摄入设置中的目标块长和硬上限。',
  KB_EMBED_FAILED: '请检查知识库的本地向量模型目录和依赖，再点击「重新入库」。',
}

function label(chunk) {
  const { unit, start, end } = chunk.location
  const range = start === end ? start : `${start}–${end}`
  return `第 ${range} ${unit === 'page' ? '页' : '段'} · 块 ${chunk.seq}`
}
</script>

<template>
  <div class="detail">
    <h3>{{ material.title }}</h3>
    <div v-if="material.state === 'failed'" class="failure" role="alert">
      <strong>{{ material.reason }}</strong>
      <code>{{ material.error_code }}</code>
      <div>{{ hints[material.error_code] || '请检查任务台中的失败记录后重试。' }}</div>
      <RouterLink v-if="material.error_code === 'KB_EMBED_FAILED'" to="/settings">打开设置</RouterLink>
    </div>
    <details v-if="material.warnings.length" class="warning" open>
      <summary>{{ material.warnings.length }} 条质量提醒</summary>
      <div v-for="(warning, i) in material.warnings" :key="i">{{ warning }}</div>
    </details>
    <template v-if="current">
      <div class="row controls">
        <select v-model="position" aria-label="按页或段落定位">
          <option v-for="(chunk, index) in material.chunks" :key="chunk.seq" :value="index">
            {{ label(chunk) }}
          </option>
        </select>
        <span class="spacer"></span>
        <button class="btn btn-sm" :disabled="position === 0" @click="position--">上一块</button>
        <button class="btn btn-sm" :disabled="position + 1 >= material.chunk_count" @click="position++">下一块</button>
      </div>
      <article :key="current.seq" aria-live="polite">{{ current.text }}</article>
      <footer>知识库出处 <code>{{ current.provenance }}</code></footer>
    </template>
  </div>
</template>

<style scoped>
.detail { padding: 20px; overflow-wrap: anywhere; }
h3 { margin: 0 0 16px; font-size: 16px; }
.controls { flex-wrap: wrap; }
select { padding: 6px 10px; color: var(--c-text); background: white; max-width: 100%; border: 1px solid var(--c-border-strong); border-radius: var(--radius-sm); }
article { white-space: pre-wrap; margin: 18px 0; max-height: 48vh; overflow: auto; line-height: 1.95; }
footer { padding-top: 14px; border-top: 1px solid var(--c-border); color: var(--c-text-2); font-size: 12px; }
code { font: 12px var(--mono); }
.failure, .warning { padding: 14px; border-radius: var(--radius-sm); margin-bottom: 16px; max-height: 180px; overflow: auto; }
.failure { color: #9c211b; background: var(--c-danger-soft); }
.failure code { display: block; margin: 4px 0; }
.failure a { text-decoration: underline; }
.warning { color: #8e4b00; background: var(--c-warn-soft); }
summary { font-weight: 600; cursor: pointer; }
</style>
