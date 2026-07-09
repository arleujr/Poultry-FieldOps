import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import type { UserRole } from '@/types/api'

const routes: RouteRecordRaw[] = [
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { public: true } },
  {
    path: '/',
    component: () => import('@/layouts/AppShell.vue'),
    children: [
      { path: '', name: 'dashboard', component: () => import('@/views/DashboardView.vue') },
      { path: 'farms', name: 'farms', component: () => import('@/views/FarmsView.vue') },
      { path: 'agenda', name: 'agenda', component: () => import('@/views/AgendaView.vue') },
      { path: 'feed', name: 'feed-center', component: () => import('@/views/FeedCenterView.vue') },
      { path: 'flocks/new', name: 'new-flock', component: () => import('@/views/NewFlockView.vue'), meta: { roles: ['ADMIN', 'MANAGER', 'TECHNICIAN'] satisfies UserRole[] } },
      { path: 'flocks/:id', name: 'flock-detail', component: () => import('@/views/FlockDetailView.vue') },
      { path: 'daily-record', name: 'daily-record', component: () => import('@/views/DailyRecordWizardView.vue'), meta: { roles: ['ADMIN', 'FARM_WORKER'] satisfies UserRole[] } },
      { path: 'weighing', name: 'weighing', component: () => import('@/views/WeighingView.vue'), meta: { roles: ['ADMIN', 'FARM_WORKER'] satisfies UserRole[] } },
      { path: 'occurrences', name: 'occurrences', component: () => import('@/views/OccurrencesView.vue') },
      { path: 'notifications', name: 'notifications', component: () => import('@/views/NotificationsView.vue') },
      { path: 'alerts', name: 'alerts', component: () => import('@/views/AlertsView.vue') },
      { path: 'admin', name: 'admin', component: () => import('@/views/AdminView.vue'), meta: { roles: ['ADMIN'] satisfies UserRole[] } }
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/' }
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 })
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.isAuthenticated) await auth.restore()
  if (!to.meta.public && !auth.isAuthenticated) return { name: 'login', query: { redirect: to.fullPath } }
  if (to.name === 'login' && auth.isAuthenticated) return { name: 'dashboard' }
  const requiredRoles = to.meta.roles as UserRole[] | undefined
  if (requiredRoles && !auth.hasRole(...requiredRoles)) return { name: 'dashboard' }
  return true
})

export default router
