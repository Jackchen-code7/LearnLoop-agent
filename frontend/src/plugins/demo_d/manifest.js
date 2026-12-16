/**
 * 依赖链演示组的前端清单（由组入口 demo.d 提供）。
 *
 * 组内其余插件（demo.b / demo.c / demo.e）没有前端目录：它们不需要界面，
 * 也不应该各自声明 nav —— 一组只允许一个入口。
 */
export default {
  id: 'demo.d',
  group: 'demo_chain',
  title: '空白插件 D',
  order: 490,
  nav: { label: '依赖链演示', icon: '⌘', note: 'b → c → d，e → d' },
  routes: [
    {
      path: '/demo-d',
      name: 'demo-d',
      title: '依赖链演示',
      component: () => import('./views/DemoDPage.vue'),
    },
  ],
}
