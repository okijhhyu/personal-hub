<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Habit } from '../api'
import { addDays, fromIso, todayIso } from '../dates'
import { intlLocale } from '../i18n'
import { useUi } from '../stores/ui'
import ConfirmDialog from './ConfirmDialog.vue'

const ui = useUi()
const { t } = useI18n()
const habits = ref<Habit[] | null>(null)
const failed = ref(false)
const newName = ref('')
const adding = ref(false)
const actionError = ref('')
const removing = ref<Habit | null>(null)
const today = todayIso()
const COLORS = ['#0e7c73', '#2f6fdb', '#8a4fd0', '#d4572a', '#c23a6b', '#6b7a1f']

async function load() {
  failed.value = false
  try { habits.value = await api.habits() } catch { failed.value = true }
}
onMounted(load)

const isFuture = computed(() => ui.selectedDay > today)
// 14 days ending at the selected day (or today when the selected day is in the future)
const strip = computed(() => {
  const end = ui.selectedDay > today ? today : ui.selectedDay
  return Array.from({ length: 14 }, (_, i) => addDays(end, i - 13))
})
const dayLabel = (iso: string) => new Intl.DateTimeFormat(intlLocale(), { day: 'numeric', month: 'short' }).format(fromIso(iso))
const selectedLabel = computed(() => new Intl.DateTimeFormat(intlLocale(), { dateStyle: 'long' }).format(fromIso(ui.selectedDay)))
const doneCount = computed(() => (habits.value ?? []).filter((h) => h.done_dates.includes(ui.selectedDay)).length)

async function toggle(h: Habit, day: string) {
  if (day > today) return
  actionError.value = ''
  try {
    const updated = await api.toggleHabit(h.id, day)
    habits.value = habits.value!.map((x) => (x.id === h.id ? updated : x))
  } catch { actionError.value = t('errors.generic') }
}
async function add() {
  const name = newName.value.trim()
  if (!name) return
  adding.value = true
  actionError.value = ''
  try {
    const color = COLORS[(habits.value?.length ?? 0) % COLORS.length]
    habits.value = [...(habits.value ?? []), await api.createHabit(name, color)]
    newName.value = ''
  } catch { actionError.value = t('errors.generic') } finally { adding.value = false }
}
async function remove() {
  const h = removing.value!
  removing.value = null
  try { await api.deleteHabit(h.id); habits.value = habits.value!.filter((x) => x.id !== h.id) } catch { actionError.value = t('errors.generic') }
}
watch(() => ui.selectedDay, () => {}) // strip and checks are derived from selectedDay
</script>

<template>
  <section class="tile habits" :aria-label="$t('habits.title')">
    <header>
      <h2>{{ $t('habits.title') }}</h2>
      <span v-if="habits?.length" class="small muted">{{ $t('habits.progress', { done: doneCount, total: habits.length }) }}</span>
    </header>
    <div class="body stack">
      <p class="small"><strong>{{ $t('habits.forDay') }}:</strong> {{ selectedLabel }}</p>
      <p v-if="isFuture" class="banner">{{ $t('habits.future') }}</p>

      <div v-if="failed" class="state error" role="alert"><p>{{ $t('habits.loadError') }}</p><button class="btn sm" @click="load">{{ $t('common.retry') }}</button></div>
      <div v-else-if="!habits" class="stack"><div class="skeleton" /><div class="skeleton" style="width: 70%" /></div>
      <p v-else-if="!habits.length" class="muted">{{ $t('habits.empty') }}</p>

      <ul v-else class="list">
        <li v-for="h in habits" :key="h.id">
          <div class="row">
            <button class="check" :class="{ done: h.done_dates.includes(ui.selectedDay) }" :style="{ '--c': h.color }" :disabled="isFuture" role="checkbox" :aria-checked="h.done_dates.includes(ui.selectedDay)" :aria-label="h.name + ', ' + selectedLabel" @click="toggle(h, ui.selectedDay)">
              <span v-if="h.done_dates.includes(ui.selectedDay)">✓</span>
            </button>
            <div class="grow">
              <strong>{{ h.name }}</strong>
              <p class="muted small">{{ $t('habits.streak', { n: h.streak }, h.streak) }} · {{ $t('habits.total', { n: h.total_done }) }}</p>
            </div>
            <button class="btn ghost sm" :aria-label="$t('common.delete') + ': ' + h.name" @click="removing = h">✕</button>
          </div>
          <div class="strip" :aria-label="$t('habits.history')">
            <button v-for="d in strip" :key="d" class="dot" :class="{ on: h.done_dates.includes(d), cur: d === ui.selectedDay }" :style="{ '--c': h.color }" :title="dayLabel(d)" :aria-label="dayLabel(d) + ': ' + (h.done_dates.includes(d) ? $t('habits.done') : $t('habits.notDone'))" @click="toggle(h, d)" />
          </div>
        </li>
      </ul>

      <form class="row" @submit.prevent="add">
        <input v-model="newName" type="text" maxlength="80" :placeholder="$t('habits.placeholder')" :aria-label="$t('habits.placeholder')" class="grow" />
        <button class="btn primary" :disabled="adding || !newName.trim()">{{ $t('common.add') }}</button>
      </form>
      <p v-if="actionError" class="err" role="alert">{{ actionError }}</p>
      <p class="muted small">{{ $t('habits.history') }}: {{ $t('habits.historyHint') }}</p>
    </div>

    <ConfirmDialog v-if="removing" :title="$t('habits.deleteTitle')" :message="$t('habits.deleteMessage', { name: removing.name })" :confirm-label="$t('common.delete')" danger @confirm="remove" @close="removing = null" />
  </section>
</template>

<style scoped>
.list { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
.list li { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; display: grid; gap: 8px; }
.check { width: 32px; height: 32px; border-radius: 8px; border: 2px solid var(--c); background: #fff; color: #fff; font-weight: 700; display: grid; place-items: center; flex: none; }
.check.done { background: var(--c); }
.check:disabled { opacity: 0.4; cursor: not-allowed; }
.strip { display: flex; gap: 4px; flex-wrap: wrap; }
.dot { width: 16px; height: 16px; border-radius: 4px; border: 1px solid var(--line); background: #e5ecee; padding: 0; }
.dot.on { background: var(--c); border-color: var(--c); }
.dot.cur { outline: 2px solid var(--ink); outline-offset: 1px; }
</style>
