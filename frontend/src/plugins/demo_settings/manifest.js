/**
 * 前端插件清单（只有设置面板，没有独立页面）。
 *
 * 绝大多数插件只需要后端声明设置字段；只有当"控件表达不了"时
 * 才需要 settingsPanels——它会被渲染在设置页底部固定位置。
 */
export default {
  id: 'demo.settings',
  title: '示例插件 · 设置分组',
  order: 510,
  settingsPanels: [
    {
      name: 'demo-settings-panel',
      label: '示例插件 · 现场调试',
      component: () => import('./SettingsPanel.vue'),
    },
  ],
}
