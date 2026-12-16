/**
 * 空白插件 A 的前端清单。
 *
 * 本插件自成一组（未声明 group），且是该组唯一入口：
 * nav 与 routes 都只有它一处声明，因此侧栏只会出现一个「空白功能 A」。
 */
export default {
  id: 'demo.a',
  title: '空白插件 A',
  order: 480,
  nav: { label: '空白功能 A', icon: '▧', note: '单插件组' },
  routes: [
    {
      path: '/demo-a',
      name: 'demo-a',
      title: '空白功能 A',
      component: () => import('./views/DemoAPage.vue'),
    },
  ],
}
