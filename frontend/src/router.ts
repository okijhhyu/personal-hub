import { createRouter, createWebHistory } from 'vue-router'
import { useSession } from './stores/session'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: () => import('./views/DashboardView.vue'), meta: { auth: true } },
    { path: '/login', component: () => import('./views/LoginView.vue') },
    { path: '/register', component: () => import('./views/RegisterView.vue') },
  ],
})

router.beforeEach(async (to) => {
  const session = useSession()
  if (!session.ready) await session.init()
  if (to.meta.auth && !session.user) return '/login'
  if (!to.meta.auth && session.user) return '/'
})
