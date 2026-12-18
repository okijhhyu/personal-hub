<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import { daysUntilBirthday, fromIso } from '../dates'
import { intlLocale } from '../i18n'
import { useSession } from '../stores/session'

const session = useSession()
const glyph: Record<string, string> = {
  aries: '♈', taurus: '♉', gemini: '♊', cancer: '♋', leo: '♌', virgo: '♍', libra: '♎', scorpio: '♏',
  sagittarius: '♐', capricorn: '♑', aquarius: '♒', pisces: '♓',
}
const user = computed(() => session.user!)
const days = computed(() => daysUntilBirthday(user.value.birth_date))
const country = computed(() => new Intl.DisplayNames(intlLocale(), { type: 'region' }).of(user.value.country) ?? user.value.country)
const born = computed(() => new Intl.DateTimeFormat(intlLocale(), { dateStyle: 'long' }).format(fromIso(user.value.birth_date)))

const extra = ref<{ fact: string; tip: string } | null>(null)
const failed = ref(false)
async function load() {
  if (!session.hasAccess) return
  failed.value = false
  try { extra.value = await api.daily() } catch { failed.value = true }
}
onMounted(load)
watch(() => session.user?.language, load)
</script>

<template>
  <section class="tile" :aria-label="$t('profile.title')">
    <header><h2>{{ $t('profile.title') }}</h2></header>
    <div class="body stack">
      <div class="row">
        <div class="grow">
          <p><strong>{{ $t('profile.age', { n: user.age }) }}</strong></p>
          <p class="muted small">{{ born }} · {{ country }}</p>
        </div>
        <div style="text-align: right">
          <p style="font-size: 1.6rem; line-height: 1" aria-hidden="true">{{ glyph[user.zodiac] }}</p>
          <p class="small">{{ $t('zodiac.' + user.zodiac) }}</p>
        </div>
      </div>
      <p class="small">{{ days === 0 ? $t('profile.birthdayToday') : $t('profile.birthdayIn', { n: days }, days) }}</p>
      <div v-if="session.hasAccess && extra" class="stack small" style="border-top: 1px solid var(--line); padding-top: 10px">
        <p><strong>{{ $t('profile.fact') }}:</strong> {{ extra.fact }}</p>
        <p><strong>{{ $t('profile.tip') }}:</strong> {{ extra.tip }}</p>
      </div>
      <p v-else-if="session.hasAccess && failed" class="err small">{{ $t('errors.generic') }} <button class="btn sm" @click="load">{{ $t('common.retry') }}</button></p>
      <div v-else-if="session.hasAccess" class="skeleton" style="width: 80%" />
    </div>
  </section>
</template>
