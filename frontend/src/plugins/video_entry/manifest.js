/**
 * 视频知识化（组 video）的前端清单：由组入口 video.entry 提供唯一界面与导航入口。
 * 组内其余插件（video.fetch / video.transcribe）不建前端目录。
 */
export default {
  id: 'video.entry',
  group: 'video',
  title: '视频知识化',
  order: 650,
  nav: { label: '视频知识化', icon: '▶', note: '链接/文件 · 转写 · 时间轴 · 入库' },
  routes: [
    {
      path: '/video',
      name: 'video',
      title: '视频知识化',
      component: () => import('./views/VideoPage.vue'),
    },
  ],
}
