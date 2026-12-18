import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import { setAgeBlockedHandler, setUnauthorizedHandler } from './api'
import { i18n } from './i18n'
import { router } from './router'
import { useSession } from './stores/session'
import './styles.css'

const app = createApp(App)
const pinia = createPinia()
app.use(pinia).use(i18n).use(router)
setUnauthorizedHandler(() => { useSession().logout(); router.push('/login') })
setAgeBlockedHandler(() => { void useSession().reload() })
app.mount('#app')
