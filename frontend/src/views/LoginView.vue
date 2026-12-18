<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { ApiError } from '../api'
import LangSwitch from '../components/LangSwitch.vue'
import { useSession } from '../stores/session'

const { t } = useI18n()
const router = useRouter()
const session = useSession()
const email = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = ''
  busy.value = true
  try {
    await session.login(email.value.trim(), password.value)
    router.push('/')
  } catch (e) {
    error.value = e instanceof ApiError && e.status === 0 ? t('errors.network') : e instanceof ApiError && e.status === 401 ? t('auth.wrongCredentials') : t('errors.generic')
  } finally { busy.value = false }
}
</script>

<template>
  <main class="auth">
    <form class="card" @submit.prevent="submit">
      <div class="row"><h1 class="grow">{{ $t('auth.loginTitle') }}</h1><LangSwitch /></div>
      <label class="field"><span>{{ $t('auth.email') }}</span><input v-model="email" type="email" autocomplete="email" required /></label>
      <label class="field"><span>{{ $t('auth.password') }}</span><input v-model="password" type="password" autocomplete="current-password" required /></label>
      <p v-if="error" class="err" role="alert">{{ error }}</p>
      <button class="btn primary" :disabled="busy">{{ busy ? $t('common.loading') : $t('auth.login') }}</button>
      <p class="muted">{{ $t('auth.noAccount') }} <RouterLink to="/register">{{ $t('auth.register') }}</RouterLink></p>
    </form>
  </main>
</template>
