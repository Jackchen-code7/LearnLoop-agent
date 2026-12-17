/**
 * 作业辅导（组 tutor）的前端清单：由组入口 tutor.entry 提供唯一界面与导航入口。
 * 组内其余插件（tutor.parse / tutor.plan / tutor.guide / tutor.draft）不建前端目录。
 */
export default {
  id: 'tutor.entry',
  group: 'tutor',
  title: '作业辅导',
  order: 700,
  nav: { label: '作业辅导', icon: '✎', note: '解析 · 步骤 · 分级指导 · 草稿检查' },
  routes: [
    {
      path: '/tutor',
      name: 'tutor',
      title: '作业辅导',
      component: () => import('./views/TutorPage.vue'),
    },
  ],
}
