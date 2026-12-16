<script setup>
import { useRoute } from 'vue-router'

const route = useRoute()
</script>

<template>
  <div class="card">
    <h2>页面不存在</h2>
    <p class="muted">
      路径 <code>{{ route.fullPath }}</code> 没有对应的页面。
    </p>
    <p class="muted">
      如果这是一个插件页面，检查该插件的 <code>src/plugins/&lt;id&gt;/manifest.js</code>
      里是否声明了这条路由，以及目录名是否等于插件 id 的下划线形式。
    </p>
    <RouterLink class="btn btn-ghost" to="/home">回平台总览</RouterLink>
  </div>
</template>

<style scoped>
.card { background: var(--c-surface); border: 1px solid var(--c-border); border-radius: 12px; padding: 20px; max-width: 640px; }
h2 { margin: 0 0 8px; font-size: 15px; }
p { font-size: 13px; }
</style>
