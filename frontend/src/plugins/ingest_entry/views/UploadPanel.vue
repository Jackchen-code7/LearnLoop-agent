<script setup>
import { computed, onMounted, ref } from 'vue'
import { getSettings } from '../../../api/settings'
import { describeError } from '../../../api/request'
import { fileSize, uploadMaterial } from '../api'

const emit = defineEmits(['uploaded'])
const input = ref(null)
const selected = ref(null)
const busy = ref(false)
const dragging = ref(false)
const formats = ref([])
const maxMb = ref(null)
const error = ref('')
const ready = computed(() => formats.value.length > 0 && maxMb.value > 0)
const accept = computed(() => formats.value.map(form => '.' + form).join(','))

async function loadSettings() {
  error.value = ''
  try {
    const { values } = await getSettings()
    formats.value = values['ingest.allowed_forms'].split(',')
      .map(entry => entry.trim().toLowerCase().replace(/^\./, '')).filter(Boolean)
    maxMb.value = values['storage.max_upload_mb']
    if (!ready.value) error.value = '请在设置页检查资料摄入格式和文件大小上限。'
  } catch (err) {
    error.value = describeError(err)
  }
}

function choose(files) {
  dragging.value = false
  if (busy.value || !ready.value || !files?.length) return
  selected.value = null
  error.value = ''
  const file = files[0]
  const extension = file.name.slice(file.name.lastIndexOf('.') + 1).toLowerCase()
  if (files.length !== 1) error.value = '请一次选择一个文件。'
  else if (!formats.value.includes(extension) || !file.name.includes('.')) error.value = '格式未启用，请选择下方列出的文件类型。'
  else if (!file.size) error.value = '文件为空，请选择有文字内容的课件。'
  else if (file.size > maxMb.value * 1024 * 1024) error.value = '文件过大，请压缩或拆分后再上传。'
  else selected.value = file
  input.value.value = ''
}

async function submit() {
  if (busy.value || !selected.value) return
  busy.value = true
  error.value = ''
  try {
    const result = await uploadMaterial(selected.value)
    selected.value = null
    emit('uploaded', result.material_id)
  } catch (err) {
    error.value = err instanceof TypeError ? '网络连接失败，请刷新列表确认上传结果。' : describeError(err)
  } finally {
    busy.value = false
  }
}

onMounted(loadSettings)
</script>

<template>
  <section class="upload card" :class="{ dragging }" aria-label="上传资料"
           @dragover.prevent="dragging = true" @dragleave.self="dragging = false"
           @drop.prevent="choose($event.dataTransfer.files)">
    <div class="paper" aria-hidden="true"><i></i></div>
    <div class="info" aria-live="polite">
      <strong>{{ selected?.name || (dragging ? '松开以选择文件' : '拖拽课件到这里，或选择文件') }}</strong>
      <div v-if="ready">
        <span v-if="selected">{{ fileSize(selected.size) }} · </span>
        {{ formats.join('、').toUpperCase() }} · 每个文件最大 {{ maxMb }} MB
      </div>
      <p v-if="error" role="alert">{{ error }}</p>
    </div>
    <input ref="input" hidden type="file" :accept="accept" @change="choose($event.target.files)" />
    <button v-if="error && !ready" class="btn" @click="loadSettings">重新加载设置</button>
    <div v-else class="row">
      <button class="btn" :class="{ 'btn-primary': !selected }" :disabled="busy || !ready"
              @click="input.click()">{{ selected ? '更换文件' : '选择文件' }}</button>
      <button v-if="selected" class="btn btn-primary" :disabled="busy" @click="submit">
        {{ busy ? '上传中…' : '解析并入库' }}
      </button>
    </div>
  </section>
</template>

<style scoped>
.upload {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 20px;
  padding: 25px 28px;
  border: 1px dashed #9cb9ec;
  background: linear-gradient(105deg, #edf4ff, white 80%);
}
.upload.dragging { border-color: var(--c-primary); background: #e0edff; }
.info { flex: 1 1 220px; font-size: 13px; color: var(--c-text-2); overflow-wrap: anywhere; }
strong { display: block; font-size: 16px; color: var(--c-text); margin-bottom: 5px; }
p { margin: 4px 0 0; color: var(--c-danger); }
.paper { width: 48px; height: 54px; position: relative; }
.paper::before, .paper::after {
  content: "";
  position: absolute;
  width: 33px;
  height: 43px;
  border-radius: 5px;
  background: #90b5ff;
  transform: rotate(-13deg);
  left: 2px;
  top: 5px;
}
.paper::after {
  left: 10px;
  top: 6px;
  background: #fff;
  border: 1px solid #5284e9;
  transform: rotate(7deg);
}
.paper i {
  position: absolute;
  width: 19px;
  height: 2px;
  left: 19px;
  top: 20px;
  background: #5488f1;
  transform: rotate(7deg);
  box-shadow: 0 6px #9bbdff, 0 12px #9bbdff;
  z-index: 1;
}
</style>
