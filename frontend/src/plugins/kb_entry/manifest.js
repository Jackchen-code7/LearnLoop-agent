/**
 * 知识库（组 kb）的前端清单：由组入口 kb.entry 提供唯一界面与导航入口。
 *
 * 组内其余插件（kb.store / kb.embed / kb.search / kb.qa）不建前端目录。
 */
export default {
  id: 'kb.entry',
  group: 'kb',
  title: '知识库',
  order: 600,
  nav: { label: '知识库', icon: '▤', note: '检索 · 问答 · 浏览 · 状态' },
  routes: [
    {
      path: '/kb',
      name: 'kb',
      title: '知识库',
      component: () => import('./views/KbPage.vue'),
    },
  ],
}
