import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api, hasToken, setToken, type User } from '../api'
import { i18n, setLocale, type Lang } from '../i18n'

export const useSession = defineStore('session', () => {
  const user = ref<User | null>(null)
  const ready = ref(false)
  const lang = computed<Lang>(() => (user.value?.language ?? (i18n.global.locale.value as Lang)))

  async function init() {
    if (hasToken()) {
      try { user.value = await api.profile(); setLocale(user.value.language) } catch { setToken(null) }
    }
    ready.value = true
  }
  function accept(res: { access_token: string; user: User }) {
    setToken(res.access_token)
    user.value = res.user
    setLocale(res.user.language)
  }
  async function login(email: string, password: string) { accept(await api.login({ email, password })) }
  async function register(body: Record<string, unknown>) { accept(await api.register(body)) }
  function logout() { setToken(null); user.value = null }
  async function update(patch: Record<string, unknown>) { user.value = await api.updateProfile(patch) }
  /** News and entertainment are shown only when the server says so; the server re-checks every request anyway. */
  const hasAccess = computed(() => user.value?.access === 'ok')
  async function reload() { try { user.value = await api.profile() } catch { /* keep the current state */ } }
  async function switchLanguage(l: Lang) {
    setLocale(l)
    if (user.value) await update({ language: l })
  }
  return { user, ready, lang, hasAccess, init, login, register, logout, update, reload, switchLanguage }
})
