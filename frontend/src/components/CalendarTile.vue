<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { api, type CalendarData, type Occurrence } from '../api'
import { fromIso, monthGrid, todayIso } from '../dates'
import { intlLocale } from '../i18n'
import { useSession } from '../stores/session'
import { useUi } from '../stores/ui'
import ConfirmDialog from './ConfirmDialog.vue'
import DeleteDialog from './DeleteDialog.vue'
import EventDialog from './EventDialog.vue'

const ui = useUi()
const session = useSession()
const now = new Date()
const view = reactive({ y: now.getFullYear(), m: now.getMonth() })
const data = ref<CalendarData | null>(null)
const loading = ref(true)
const failed = ref(false)

const multiMode = ref(false)
const multi = ref<string[]>([])
const dialog = ref<null | { kind: 'new' } | { kind: 'edit'; id: number } | { kind: 'delete'; occ: Occurrence } | { kind: 'clear' }>(null)
const clearBusy = ref(false)
const notice = ref('')

const grid = computed(() => monthGrid(view.y, view.m))
const today = todayIso()

async function load() {
  loading.value = true
  failed.value = false
  try { data.value = await api.calendar(grid.value[0], grid.value[41]) } catch { failed.value = true } finally { loading.value = false }
}
watch(() => [view.y, view.m, ui.calendarVersion, session.user?.language, session.user?.country, session.user?.birth_date], load, { immediate: true })

const byDay = computed(() => {
  const map = new Map<string, { events: Occurrence[]; holiday?: string; birthday?: number }>()
  const slot = (d: string) => { if (!map.has(d)) map.set(d, { events: [] }); return map.get(d)! }
  for (const o of data.value?.occurrences ?? []) slot(o.date).events.push(o)
  for (const h of data.value?.holidays ?? []) slot(h.date).holiday = h.name
  for (const b of data.value?.birthdays ?? []) slot(b.date).birthday = b.age
  return map
})
const selected = computed(() => byDay.value.get(ui.selectedDay) ?? { events: [] })

const monthLabel = computed(() => new Intl.DateTimeFormat(intlLocale(), { month: 'long', year: 'numeric' }).format(new Date(view.y, view.m, 1)))
const weekdays = computed(() => grid.value.slice(0, 7).map((d) => new Intl.DateTimeFormat(intlLocale(), { weekday: 'short' }).format(fromIso(d))))
const dayTitle = computed(() => new Intl.DateTimeFormat(intlLocale(), { dateStyle: 'full' }).format(fromIso(ui.selectedDay)))

function shift(delta: number) {
  const d = new Date(view.y, view.m + delta, 1)
  view.y = d.getFullYear(); view.m = d.getMonth()
}
function goToday() {
  view.y = now.getFullYear(); view.m = now.getMonth(); ui.selectedDay = today
}
function click(day: string, e: MouseEvent) {
  const d = fromIso(day)
  if (e.ctrlKey || e.metaKey || e.shiftKey) multiMode.value = true
  if (multiMode.value) {
    const i = multi.value.indexOf(day)
    if (i >= 0) multi.value.splice(i, 1); else multi.value.push(day)
    multi.value.sort()
    return
  }
  ui.selectedDay = day
  if (d.getMonth() !== view.m || d.getFullYear() !== view.y) { view.y = d.getFullYear(); view.m = d.getMonth() }
}
function toggleMulti() {
  multiMode.value = !multiMode.value
  multi.value = []
}
function stopMulti() { multiMode.value = false; multi.value = [] }

const eventDates = computed(() => (multiMode.value && multi.value.length ? multi.value : [ui.selectedDay]))

function changed() { dialog.value = null; ui.bumpCalendar() }
async function clearDays() {
  clearBusy.value = true
  try {
    const r = await api.clearDays(multi.value)
    notice.value = String(r.removed)
    dialog.value = null
    ui.bumpCalendar()
  } catch { failed.value = true; dialog.value = null } finally { clearBusy.value = false }
}
const fmtTime = (o: Occurrence) => (o.all_day ? '' : `${o.start_time ?? ''}${o.end_time ? '–' + o.end_time : ''}`)
</script>

<template>
  <section class="tile calendar" :aria-label="$t('calendar.title')">
    <header>
      <h2>{{ $t('calendar.title') }}</h2>
      <button class="btn ghost sm" :aria-label="$t('calendar.prev')" @click="shift(-1)">‹</button>
      <strong class="cap" style="min-width: 8.5em; text-align: center">{{ monthLabel }}</strong>
      <button class="btn ghost sm" :aria-label="$t('calendar.next')" @click="shift(1)">›</button>
      <button class="btn ghost sm" @click="goToday">{{ $t('common.today') }}</button>
    </header>

    <div class="body stack">
      <div class="row">
        <button class="btn sm" :class="{ on: multiMode }" :aria-pressed="multiMode" @click="toggleMulti">{{ $t('calendar.selectSeveral') }}</button>
        <span class="muted small grow">{{ multiMode ? $t('calendar.multiHint') : $t('calendar.ctrlHint') }}</span>
      </div>

      <div v-if="multiMode" class="row banner" role="status">
        <span class="grow">{{ $t('calendar.selectedCount', { n: multi.length }, multi.length) }}</span>
        <button class="btn sm primary" :disabled="!multi.length" @click="dialog = { kind: 'new' }">{{ $t('calendar.addToDays') }}</button>
        <button class="btn sm" :disabled="!multi.length" @click="dialog = { kind: 'clear' }">{{ $t('calendar.clearDays') }}</button>
        <button class="btn sm" @click="stopMulti">{{ $t('calendar.done') }}</button>
      </div>
      <p v-if="notice" class="banner" role="status">{{ $t('calendar.cleared', { n: notice }) }}</p>

      <div v-if="failed" class="state error" role="alert">
        <p>{{ $t('calendar.loadError') }}</p><button class="btn sm" @click="load">{{ $t('common.retry') }}</button>
      </div>

      <div class="cal" :class="{ busy: loading }" :aria-busy="loading">
        <div v-for="w in weekdays" :key="w" class="wd">{{ w }}</div>
        <button
          v-for="day in grid" :key="day" class="cell" type="button"
          :class="{ out: fromIso(day).getMonth() !== view.m, today: day === today, sel: !multiMode && day === ui.selectedDay, multi: multi.includes(day), hol: !!byDay.get(day)?.holiday }"
          :aria-label="new Intl.DateTimeFormat(intlLocale(), { dateStyle: 'full' }).format(fromIso(day)) + (byDay.get(day)?.holiday ? ', ' + byDay.get(day)!.holiday : '')"
          :aria-pressed="multiMode ? multi.includes(day) : day === ui.selectedDay"
          :title="byDay.get(day)?.holiday"
          @click="click(day, $event)"
        >
          <span class="num">{{ fromIso(day).getDate() }}</span>
          <span v-if="byDay.get(day)?.birthday !== undefined" class="bd" aria-hidden="true">★</span>
          <span v-if="byDay.get(day)?.holiday" class="hn" aria-hidden="true">{{ byDay.get(day)!.holiday }}</span>
          <span class="dots" aria-hidden="true">
            <i v-for="o in byDay.get(day)?.events.slice(0, 3)" :key="o.event_id" :style="{ background: o.color }" />
            <b v-if="(byDay.get(day)?.events.length ?? 0) > 3">+{{ byDay.get(day)!.events.length - 3 }}</b>
          </span>
        </button>
      </div>
      <div class="legend muted small row">
        <span><i class="lg today" /> {{ $t('common.today') }}</span>
        <span><i class="lg hol" /> {{ $t('calendar.holiday') }}</span>
        <span>★ {{ $t('calendar.birthday') }}</span>
      </div>

      <div class="agenda stack">
        <div class="row">
          <h3 class="grow cap" style="font-size: 1rem">{{ dayTitle }}</h3>
          <button class="btn sm primary" @click="dialog = { kind: 'new' }">{{ $t('calendar.addEvent') }}</button>
        </div>
        <div v-if="loading && !data" class="stack"><div class="skeleton" /><div class="skeleton" style="width: 60%" /></div>
        <template v-else>
          <p v-if="selected.holiday" class="small"><span class="badge" style="background: var(--danger-soft); color: var(--danger)">{{ $t('calendar.holiday') }}</span> {{ selected.holiday }}</p>
          <p v-if="selected.birthday !== undefined" class="small"><span class="badge">★ {{ $t('calendar.birthday') }}</span> {{ $t('calendar.turns', { n: selected.birthday }) }}</p>
          <p v-if="!selected.events.length && !selected.holiday && selected.birthday === undefined" class="muted">{{ $t('calendar.empty') }}</p>
          <ul class="events">
            <li v-for="o in selected.events" :key="o.event_id + o.date" :style="{ borderLeftColor: o.color }">
              <div class="grow">
                <strong>{{ o.title }}</strong>
                <span v-if="o.recurring" class="badge" style="margin-left: 6px">{{ $t('calendar.recurring') }}</span>
                <p class="muted small">{{ o.all_day ? $t('event.allDay') : fmtTime(o) }}<template v-if="o.notes"> · {{ o.notes }}</template></p>
              </div>
              <button class="btn sm" @click="dialog = { kind: 'edit', id: o.event_id }">{{ $t('common.edit') }}</button>
              <button class="btn sm" :aria-label="$t('common.delete') + ': ' + o.title" @click="dialog = { kind: 'delete', occ: o }">{{ $t('common.delete') }}</button>
            </li>
          </ul>
        </template>
      </div>
    </div>

    <EventDialog v-if="dialog?.kind === 'new'" :dates="eventDates" @saved="changed(); stopMulti()" @close="dialog = null" />
    <EventDialog v-else-if="dialog?.kind === 'edit'" :event-id="dialog.id" @saved="changed" @close="dialog = null" />
    <DeleteDialog v-else-if="dialog?.kind === 'delete'" :occurrence="dialog.occ" @done="changed" @close="dialog = null" />
    <ConfirmDialog v-else-if="dialog?.kind === 'clear'" :title="$t('calendar.clearTitle')" :message="$t('calendar.clearMessage', { n: multi.length }, multi.length)" :confirm-label="$t('common.delete')" danger :busy="clearBusy" @confirm="clearDays" @close="dialog = null" />
  </section>
</template>

<style scoped>
.cal { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; transition: opacity 0.15s; }
.cal.busy { opacity: 0.55; }
.wd { text-align: center; font-size: 0.8rem; color: var(--muted); padding: 2px 0; }
.wd::first-letter { text-transform: uppercase; }
.cell { position: relative; display: flex; flex-direction: column; align-items: flex-start; gap: 2px; min-height: 64px; padding: 4px 5px; border: 1px solid var(--line); border-radius: 8px; background: #fff; text-align: left; overflow: hidden; }
.cell:hover { border-color: var(--teal); }
.cell.out { background: #eef2f3; color: var(--muted); }
.cell.hol { background: var(--danger-soft); border-color: #e6b6af; }
.cell.sel { outline: 3px solid var(--teal); outline-offset: -1px; }
.cell.multi { background: var(--teal-soft); border-color: var(--teal); box-shadow: inset 0 0 0 2px var(--teal); }
.num { font-weight: 600; font-size: 0.9rem; min-width: 1.6em; text-align: center; border-radius: 999px; }
.cell.today .num { background: var(--amber); color: #2a2200; }
.bd { position: absolute; top: 3px; right: 5px; color: #b9860a; font-size: 0.85rem; }
.hn { font-size: 0.64rem; line-height: 1.1; color: var(--danger); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.dots { display: flex; gap: 3px; align-items: center; margin-top: auto; }
.dots i { width: 7px; height: 7px; border-radius: 50%; }
.dots b { font-size: 0.65rem; color: var(--muted); }
.legend { gap: 14px; }
.lg { display: inline-block; width: 10px; height: 10px; border-radius: 3px; vertical-align: middle; }
.lg.today { background: var(--amber); }
.lg.hol { background: var(--danger-soft); border: 1px solid #e6b6af; }
.agenda { border-top: 1px solid var(--line); padding-top: 12px; }
.events { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.events li { display: flex; align-items: center; gap: 8px; padding: 8px 10px; background: #fff; border: 1px solid var(--line); border-left: 5px solid var(--teal); border-radius: 8px; }
@media (max-width: 640px) {
  .cell { min-height: 52px; padding: 3px; }
  .hn { display: none; }
}
</style>
