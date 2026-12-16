<script setup>
import { computed } from 'vue'

import { pluginSettingsPanels } from '../plugin-host/registry'

/**
 * 设置页的插件插槽（前端扩展点 E8）。
 *
 * 为什么需要它：绝大多数插件的设置项用声明制就够了（后端给字段，平台渲染）。
 * 但少数插件需要"按钮 + 进度 + 自定义展示"这种字段表达不了的东西，
 * 于是给它一个**固定位置**的面板，而不是让它去改 Settings.vue。
 */
const panels = computed(() => pluginSettingsPanels)
</script>

<template>
  <div v-if="panels.length" class="plugin-panels">
    <section v-for="panel in panels" :key="panel.name || panel.plugin" class="card">
      <div class="card-head">
        <h2 class="section-title">{{ panel.label || panel.plugin }}</h2>
        <span class="tag">{{ panel.plugin }}</span>
      </div>
      <component :is="panel.component" :plugin="panel.plugin" />
    </section>
  </div>
</template>

<style scoped>
.plugin-panels {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin-top: 14px;
}
.card {
  background: var(--c-surface);
  border: 1px solid var(--c-border);
  border-radius: 12px;
  padding: 16px 18px;
}
.card-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}
.section-title {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
}
.tag {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 999px;
  background: #eef2ff;
  color: #4f46e5;
}
</style>
