import { createRouter, createWebHistory } from 'vue-router'
import { auth, ensureAuth } from './auth'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('./views/LoginView.vue'),
    meta: { public: true, title: '登录' },
  },
  {
    path: '/',
    name: 'dashboard',
    component: () => import('./views/DashboardView.vue'),
    meta: { title: '工作台' },
  },
  {
    path: '/conditions',
    name: 'conditions',
    component: () => import('./views/ConditionsView.vue'),
    meta: { title: '筛选条件' },
  },
  {
    path: '/ranking',
    name: 'ranking',
    component: () => import('./views/RankingView.vue'),
    meta: { title: '当前榜单' },
  },
  {
    path: '/jobs',
    name: 'jobs',
    component: () => import('./views/JobsView.vue'),
    meta: { title: '抓取任务' },
  },
  {
    path: '/library',
    name: 'library',
    component: () => import('./views/LibraryView.vue'),
    props: { mode: 'library' },
    meta: { title: '作品库' },
  },
  {
    path: '/trash',
    name: 'trash',
    component: () => import('./views/LibraryView.vue'),
    props: { mode: 'trash' },
    meta: { title: '回收站' },
  },
  {
    path: '/schedules',
    name: 'schedules',
    component: () => import('./views/SchedulesView.vue'),
    meta: { title: '定时任务' },
  },
  {
    path: '/settings',
    name: 'settings',
    component: () => import('./views/SettingsView.vue'),
    meta: { title: '系统设置' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('./views/NotFoundView.vue'),
    meta: { title: '页面不存在' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  document.title = to.meta.title ? `${to.meta.title} · 素材雷达` : '素材雷达'
  if (to.meta.public) {
    await ensureAuth()
    if (auth.user) return { path: '/' }
    return true
  }
  await ensureAuth()
  if (!auth.user) return { path: '/login', query: { redirect: to.fullPath } }
  return true
})

export default router
