/**
 * 前端插件清单。
 *
 * 这个文件的存在本身就是"前端可扩展"的证明：
 * 新增页面 = 新增 src/plugins/<id>/ 目录 + 这个文件，
 * **不改 router/index.js，不改导航**。
 */
export default {
  id: 'demo.page',
  title: '示例插件 · 页面',
  order: 500,
  nav: { label: '示例页', icon: '★', note: '开发示例' },
  routes: [
    {
      path: '/demo',
      name: 'demo-page',
      title: '示例页',
      component: () => import('./views/DemoPage.vue'),
    },
  ],
}
