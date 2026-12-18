<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, ApiError, type EventFull } from '../api'
import { fromIso } from '../dates'
import { intlLocale } from '../i18n'
import Modal from './Modal.vue'

const props = defineProps<{ dates?: string[]; eventId?: number }>()
const emit = defineEmits<{ saved: []; close: [] }>()
const { t } = useI18n()

const COLORS = ['#0e7c73', '#2f6fdb', '#8a4fd0', '#d4572a', '#c23a6b', '#6b7a1f']
const editing = computed(() => props.eventId !== undefined)
const loading = ref(editing.value)
const busy = ref(false)
const error = ref('')
const touched = ref(false)

const form = reactive({
  title: '', notes: '', color: COLORS[0], allDay: true, start: '09:00', end: '10:00',
  startDate: props.dates?.[0] ?? '', freq: 'none' as EventFull['freq'], interval: 1, weekdays: [] as number[],
  endMode: 'never' as 'never' | 'until' | 'count', until: '', count: 10,
})
const multi = computed(() => (props.dates?.length ?? 0) > 1)

const weekdayNames = computed(() => {
  const f = new Intl.DateTimeFormat(intlLocale(), { weekday: 'short' })
  return Array.from({ length: 7 }, (_, i) => f.format(new Date(2024, 0, 1 + i))) // 1 Jan 2024 is a Monday
})
const dateLabel = (iso: string) => new Intl.DateTimeFormat(intlLocale(), { dateStyle: 'medium' }).format(fromIso(iso))

onMounted(async () => {
  if (!editing.value) { form.weekdays = [(fromIso(form.startDate).getDay() + 6) % 7]; return }
  try {
    const ev = await api.getEvent(props.eventId!)
    Object.assign(form, {
      title: ev.title, notes: ev.notes, color: ev.color, allDay: ev.all_day, start: ev.start_time ?? '09:00', end: ev.end_time ?? '10:00',
      startDate: ev.start_date, freq: ev.freq, interval: ev.interval, weekdays: ev.byweekday ?? [(fromIso(ev.start_date).getDay() + 6) % 7],
      endMode: ev.until ? 'until' : ev.count ? 'count' : 'never', until: ev.until ?? '', count: ev.count ?? 10,
    })
  } catch { error.value = t('errors.generic') } finally { loading.value = false }
})

const problems = computed(() => {
  const p: Record<string, string> = {}
  if (!form.title.trim()) p.title = t('event.errTitle')
  if (!form.allDay && form.end && form.start && form.end < form.start) p.time = t('event.errTime')
  if (form.freq !== 'none' && form.endMode === 'until' && (!form.until || form.until < form.startDate)) p.until = t('event.errUntil')
  if (form.freq !== 'none' && form.endMode === 'count' && !(form.count >= 1)) p.count = t('event.errCount')
  if (form.freq === 'weekly' && !form.weekdays.length) p.weekdays = t('event.errWeekdays')
  return p
})

function toggleDay(i: number) {
  const k = form.weekdays.indexOf(i)
  if (k >= 0) form.weekdays.splice(k, 1); else form.weekdays.push(i)
}

async function save() {
  touched.value = true
  if (Object.keys(problems.value).length) return
  busy.value = true
  error.value = ''
  const repeating = form.freq !== 'none' && !multi.value
  const body: Record<string, unknown> = {
    title: form.title.trim(), notes: form.notes.trim(), color: form.color, all_day: form.allDay,
    start_time: form.allDay ? null : form.start, end_time: form.allDay ? null : form.end,
    freq: repeating ? form.freq : 'none', interval: repeating ? form.interval : 1,
    byweekday: repeating && form.freq === 'weekly' ? [...form.weekdays] : null,
    until: repeating && form.endMode === 'until' ? form.until : null,
    count: repeating && form.endMode === 'count' ? form.count : null,
  }
  try {
    if (editing.value) await api.updateEvent(props.eventId!, { ...body, start_date: form.startDate })
    else await api.createEvents(multi.value ? { ...body, dates: props.dates } : { ...body, start_date: form.startDate })
    emit('saved')
  } catch (e) {
    error.value = e instanceof ApiError && e.status !== 0 ? e.message : t('errors.generic')
  } finally { busy.value = false }
}
</script>

<template>
  <Modal :title="editing ? $t('event.editTitle') : $t('event.newTitle')" @close="emit('close')">
    <div v-if="loading" class="skeleton" style="height: 120px" />
    <form v-else class="stack" novalidate @submit.prevent="save">
      <label class="field"><span>{{ $t('event.title') }}</span><input v-model="form.title" type="text" maxlength="200" /><small v-if="touched && problems.title" class="err">{{ problems.title }}</small></label>

      <div v-if="multi" class="banner">{{ $t('event.multiInfo', { n: dates!.length }) }}<br /><span class="small">{{ dates!.map(dateLabel).join(', ') }}</span></div>
      <label v-else class="field"><span>{{ $t('event.date') }}</span><input v-model="form.startDate" type="date" required /></label>

      <label class="row"><input v-model="form.allDay" type="checkbox" /> {{ $t('event.allDay') }}</label>
      <div v-if="!form.allDay" class="two">
        <label class="field"><span>{{ $t('event.from') }}</span><input v-model="form.start" type="time" /></label>
        <label class="field"><span>{{ $t('event.to') }}</span><input v-model="form.end" type="time" /></label>
      </div>
      <small v-if="touched && problems.time" class="err">{{ problems.time }}</small>

      <div class="field"><span style="font-weight: 600">{{ $t('event.color') }}</span>
        <div class="row">
          <button v-for="c in COLORS" :key="c" type="button" :aria-label="c" :aria-pressed="form.color === c" :style="{ background: c, width: '26px', height: '26px', borderRadius: '50%', border: form.color === c ? '3px solid var(--ink)' : '2px solid #fff', boxShadow: '0 0 0 1px var(--line)' }" @click="form.color = c" />
        </div>
      </div>

      <fieldset class="stack" style="border: 1px solid var(--line); border-radius: var(--radius-sm); padding: 10px 12px; margin: 0">
        <legend style="font-weight: 600; padding: 0 4px">{{ $t('event.repeat') }}</legend>
        <p v-if="multi" class="muted small">{{ $t('event.repeatMulti') }}</p>
        <template v-else>
          <select v-model="form.freq" :aria-label="$t('event.repeat')">
            <option value="none">{{ $t('event.freq.none') }}</option>
            <option value="daily">{{ $t('event.freq.daily') }}</option>
            <option value="weekly">{{ $t('event.freq.weekly') }}</option>
            <option value="monthly">{{ $t('event.freq.monthly') }}</option>
            <option value="yearly">{{ $t('event.freq.yearly') }}</option>
          </select>
          <template v-if="form.freq !== 'none'">
            <label class="row">{{ $t('event.every') }} <input v-model.number="form.interval" type="number" min="1" max="365" style="width: 80px" /> {{ $t('event.unit.' + form.freq, form.interval) }}</label>
            <div v-if="form.freq === 'weekly'" class="chips">
              <button v-for="(n, i) in weekdayNames" :key="i" type="button" class="chip" :class="{ on: form.weekdays.includes(i) }" :aria-pressed="form.weekdays.includes(i)" @click="toggleDay(i)">{{ n }}</button>
            </div>
            <small v-if="touched && problems.weekdays" class="err">{{ problems.weekdays }}</small>
            <div class="stack">
              <label class="row"><input v-model="form.endMode" type="radio" value="never" /> {{ $t('event.endNever') }}</label>
              <label class="row"><input v-model="form.endMode" type="radio" value="until" /> {{ $t('event.endUntil') }} <input v-model="form.until" type="date" :disabled="form.endMode !== 'until'" style="width: auto" /></label>
              <small v-if="touched && problems.until" class="err">{{ problems.until }}</small>
              <label class="row"><input v-model="form.endMode" type="radio" value="count" /> {{ $t('event.endCount') }} <input v-model.number="form.count" type="number" min="1" max="1000" :disabled="form.endMode !== 'count'" style="width: 90px" /> {{ $t('event.times') }}</label>
              <small v-if="touched && problems.count" class="err">{{ problems.count }}</small>
            </div>
          </template>
        </template>
      </fieldset>

      <label class="field"><span>{{ $t('event.notes') }}</span><textarea v-model="form.notes" rows="2" maxlength="1000" /></label>
      <p v-if="error" class="err" role="alert">{{ error }}</p>
      <button hidden />
    </form>
    <template #footer>
      <button class="btn" @click="emit('close')">{{ $t('common.cancel') }}</button>
      <button class="btn primary" :disabled="busy || loading" @click="save">{{ busy ? $t('common.loading') : $t('common.save') }}</button>
    </template>
  </Modal>
</template>
