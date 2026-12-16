import { createRouter, createWebHistory } from 'vue-router'

import { pluginRoutes } from '../plugin-host/registry'

// 平台自身的页面：**只有平台能力**（总览、任务台、设置）。
// 任何业务页面都属于插件，由 registry.js 自动发现后追加到 routes 里。
const baseRoutes = [
  { path: '/', redirect: '/home' },
  {
    path: '/home',
    name: 'home',
    component: () => import('../views/Home.vue'),
    meta: { title: '平台总览', icon: '⌂' },
  },
  {
    path: '/tasks',
    name: 'tasks',
    component: () => import('../views/TaskCenter.vue'),
    meta: { title: '任务台', icon: '◎' },
  },
  {
    path: '/settings',
    name: 'settings',
    component: () => import('../views/Settings.vue'),
    meta: { title: '设置', icon: '⚙' },
  },
]

const routes = [
  ...baseRoutes,
  ...pluginRoutes,
  // 兜底必须最后；`/:pathMatch(.*)*` 是 vue-router 4 的写法
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('../views/NotFound.vue'),
    meta: { title: '页面不存在' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.afterEach((to) => {
  document.title = to.meta?.title ? `${to.meta.title} · 媒体知识化平台` : '媒体知识化平台'
})

export default router
