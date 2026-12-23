export default {
  id: 'ingest.entry',
  group: 'ingest',
  title: '资料库',
  order: 590,
  nav: { label: '资料库', icon: '▥', note: '上传 · 解析 · 入库' },
  routes: [
    {
      path: '/ingest',
      name: 'ingest',
      title: '资料库',
      component: () => import('./views/IngestPage.vue'),
    },
  ],
}
