<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { api, ApiError, type Catalog } from '../api'
import { intlLocale } from '../i18n'
import { isEligible, MIN_AGE, todayIso } from '../dates'
import LangSwitch from '../components/LangSwitch.vue'
import { useSession } from '../stores/session'

const { t, locale } = useI18n()
const router = useRouter()
const session = useSession()

const catalog = ref<Catalog | null>(null)
const loadError = ref(false)
const form = reactive({ name: '', email: '', password: '', birth_date: '', country: '', topics: [] as string[], source_ids: [] as string[] })
const touched = ref(false)
const error = ref('')
const busy = ref(false)
const maxDate = todayIso()
// interests and sources only exist from the minimum age; below it the news sections are never offered
const eligible = computed(() => isEligible(form.birth_date))

async function load() {
  loadError.value = false
  try { catalog.value = await api.catalog() } catch { loadError.value = true }
}
onMounted(load)

const countries = computed(() => {
  const names = new Intl.DisplayNames(intlLocale(), { type: 'region' })
  void locale.value
  return (catalog.value?.countries ?? [])
    .map((code) => ({ code, name: names.of(code) ?? code }))
    .sort((a, b) => a.name.localeCompare(b.name, intlLocale()))
})
const sourcesForTopics = computed(() => (catalog.value?.sources ?? []).filter((s) => form.topics.includes(s.topic)))

// choosing a topic selects every feed of that topic; the user can then untick feeds
watch(() => form.topics.slice(), (now, before) => {
  const added = now.filter((x) => !before.includes(x))
  for (const s of catalog.value?.sources ?? []) if (added.includes(s.topic) && !form.source_ids.includes(s.id)) form.source_ids.push(s.id)
  form.source_ids = form.source_ids.filter((id) => now.includes(catalog.value!.sources.find((s) => s.id === id)!.topic))
})

function toggle(list: string[], v: string) {
  const i = list.indexOf(v)
  if (i >= 0) list.splice(i, 1); else list.push(v)
}

const problems = computed(() => {
  const p: Record<string, string> = {}
  if (!form.name.trim()) p.name = t('auth.errName')
  if (!/^\S+@\S+\.\S+$/.test(form.email)) p.email = t('auth.errEmail')
  if (form.password.length < 8) p.password = t('auth.errPassword')
  if (!form.birth_date) p.birth_date = t('auth.errBirthRequired')
  else if (form.birth_date >= maxDate) p.birth_date = t('auth.errBirthFuture')
  else if (form.birth_date < '1900-01-01') p.birth_date = t('auth.errBirthOld')
  if (!form.country) p.country = t('auth.errCountry')
  if (eligible.value && !form.topics.length) p.topics = t('auth.errTopics')
  else if (eligible.value && !form.source_ids.length) p.sources = t('auth.errSources')
  return p
})

async function submit() {
  touched.value = true
  error.value = ''
  if (Object.keys(problems.value).length) return
  busy.value = true
  try {
    await session.register({ ...form, topics: eligible.value ? form.topics : [], source_ids: eligible.value ? form.source_ids : [], email: form.email.trim(), name: form.name.trim(), language: locale.value })
    router.push('/')
  } catch (e) {
    error.value = e instanceof ApiError ? (e.status === 0 ? t('errors.network') : e.status === 409 ? t('auth.emailTaken') : e.message) : t('errors.generic')
  } finally { busy.value = false }
}
</script>

<template>
  <main class="auth">
    <form class="card" novalidate @submit.prevent="submit">
      <div class="row"><h1 class="grow">{{ $t('auth.registerTitle') }}</h1><LangSwitch /></div>
      <p class="muted">{{ $t('auth.registerHint') }}</p>

      <div v-if="loadError" class="banner error" role="alert">
        {{ $t('errors.catalog') }} <button type="button" class="btn sm" @click="load">{{ $t('common.retry') }}</button>
      </div>

      <label class="field"><span>{{ $t('auth.name') }}</span><input v-model="form.name" type="text" autocomplete="given-name" maxlength="80" /><small v-if="touched && problems.name" class="err">{{ problems.name }}</small></label>
      <div class="two">
        <label class="field"><span>{{ $t('auth.email') }}</span><input v-model="form.email" type="email" autocomplete="email" /><small v-if="touched && problems.email" class="err">{{ problems.email }}</small></label>
        <label class="field"><span>{{ $t('auth.password') }}</span><input v-model="form.password" type="password" autocomplete="new-password" /><small v-if="touched && problems.password" class="err">{{ problems.password }}</small></label>
      </div>
      <div class="two">
        <label class="field"><span>{{ $t('auth.birthDate') }}</span><input v-model="form.birth_date" type="date" min="1900-01-01" :max="maxDate" /><small v-if="touched && problems.birth_date" class="err">{{ problems.birth_date }}</small></label>
        <label class="field">
          <span>{{ $t('auth.country') }}</span>
          <select v-model="form.country"><option value="" disabled>{{ $t('auth.countryPick') }}</option><option v-for="c in countries" :key="c.code" :value="c.code">{{ c.name }}</option></select>
          <small v-if="touched && problems.country" class="err">{{ problems.country }}</small>
        </label>
      </div>

      <p v-if="form.birth_date && !eligible && !problems.birth_date" class="banner" role="status">{{ $t('access.registerNote', { n: MIN_AGE }) }}</p>

      <fieldset v-if="eligible" class="stack" style="border: 0; padding: 0; margin: 0">
        <legend style="font-weight: 600; margin-bottom: 6px">{{ $t('auth.interests') }}</legend>
        <div class="chips">
          <button v-for="topic in catalog?.topics ?? []" :key="topic" type="button" class="chip" :class="{ on: form.topics.includes(topic) }" :aria-pressed="form.topics.includes(topic)" @click="toggle(form.topics, topic)">{{ $t('topics.' + topic) }}</button>
        </div>
        <small v-if="touched && problems.topics" class="err">{{ problems.topics }}</small>
      </fieldset>

      <fieldset v-if="eligible && sourcesForTopics.length" class="stack" style="border: 0; padding: 0; margin: 0">
        <legend style="font-weight: 600; margin-bottom: 6px">{{ $t('auth.sources') }}</legend>
        <label v-for="s in sourcesForTopics" :key="s.id" class="row small">
          <input type="checkbox" :checked="form.source_ids.includes(s.id)" @change="toggle(form.source_ids, s.id)" />
          <span class="grow">{{ s.name }}</span><span class="muted">{{ $t('topics.' + s.topic) }} · {{ s.lang.toUpperCase() }}</span>
        </label>
        <small v-if="touched && problems.sources" class="err">{{ problems.sources }}</small>
      </fieldset>

      <p v-if="error" class="err" role="alert">{{ error }}</p>
      <button class="btn primary" :disabled="busy || !catalog">{{ busy ? $t('common.loading') : $t('auth.register') }}</button>
      <p class="muted">{{ $t('auth.haveAccount') }} <RouterLink to="/login">{{ $t('auth.login') }}</RouterLink></p>
    </form>
  </main>
</template>
