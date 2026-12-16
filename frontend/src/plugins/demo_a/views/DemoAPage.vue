<script setup>
/**
 * 空白功能界面 A。
 *
 * 单插件组的入口页面：不含任何业务逻辑，只说明本组的构成与规则，
 * 用于验证"一个插件 = 一组 = 一个界面"的最小链路。
 */
const facts = [
  { label: '组键', value: 'demo.a（未声明 group，自身成组）' },
  { label: '组成员', value: '1 个（本插件）' },
  { label: '前端入口', value: 'demo.a（frontend_entry: True）' },
  { label: '依赖', value: '无' },
]
</script>

<template>
  <div class="page">
    <section class="card">
      <h2>空白功能界面 A</h2>
      <p class="muted">
        本页面由插件 <code>demo.a</code> 提供。它是对应插件组唯一的前端界面，
        侧栏中只会出现一个入口。
      </p>

      <table class="table">
        <tbody>
          <tr v-for="item in facts" :key="item.label">
            <td class="key">{{ item.label }}</td>
            <td>{{ item.value }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section class="card">
      <h2>规则</h2>
      <ul class="list">
        <li>一个插件组至多有一个插件声明 <code>frontend_entry: True</code>，即至多一个侧栏功能界面。</li>
        <li>组内其余插件必须位于入口插件的依赖链上；否则加载器会拒绝该成员。</li>
        <li>组内没有任何入口插件是合法的（纯能力组），此时该组不产生侧栏入口。</li>
      </ul>
      <p class="muted small">
        多插件组的示例见侧栏「依赖链演示」（<code>demo.b</code> / <code>demo.c</code> /
        <code>demo.d</code> / <code>demo.e</code>）。
      </p>
    </section>
  </div>
</template>

<style scoped>
.page { display: flex; flex-direction: column; gap: 14px; max-width: 820px; }
.card {
  background: var(--c-surface);
  border: 1px solid var(--c-border);
  border-radius: var(--radius);
  padding: 16px 18px;
}
h2 { margin: 0 0 8px; font-size: 14px; font-weight: 650; }
p { font-size: 13px; line-height: 1.75; margin: 0 0 8px; }
.table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.table td { padding: 6px 8px; border-bottom: 1px solid var(--c-border); }
.key { color: var(--c-muted); width: 120px; }
.list { margin: 0; padding-left: 20px; font-size: 13px; line-height: 1.9; }
.small { font-size: 11.5px; }
code { font-family: var(--mono); font-size: 12px; }
</style>
