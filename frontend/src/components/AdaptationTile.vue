<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type AdaptationState, type WeightRow } from '../api'
import { intlLocale } from '../i18n'
import { useSession } from '../stores/session'
import { useUi } from '../stores/ui'
import ConfirmDialog from './ConfirmDialog.vue'

const ui = useUi()
const session = useSession()
const { t } = useI18n()
const state = ref<AdaptationState | null>(null)
const failed = ref(false)
const confirming = ref(false)
const busy = ref(false)
const showParams = ref(false)
const done = ref(false)

async function load() {
  failed.value = false
  try { state.value = await api.adaptation() } catch { failed.value = true }
}
onMounted(load)
watch(() => [ui.adaptationVersion, session.user?.topics.join(',')], load)

const pct = (w: number) => {
  const p = state.value!.params
  return Math.max(2, Math.min(100, ((w - p.min_weight) / (p.max_weight - p.min_weight)) * 100))
}
const markerAt = () => ((1 - state.value!.params.min_weight) / (state.value!.params.max_weight - state.value!.params.min_weight)) * 100
const time = (iso: string) => new Intl.DateTimeFormat(intlLocale(), { dateStyle: 'short', timeStyle: 'short' }).format(new Date(iso))
const sign = (n: number) => (n > 0 ? '+' : '') + n.toFixed(2)
const label = (r: WeightRow, kind: 'topic' | 'source') => (kind === 'topic' ? t('topics.' + r.key) : r.name ?? r.key)

async function reset() {
  busy.value = true
  try {
    await api.resetAdaptation()
    confirming.value = false
    done.value = true
    ui.bumpAdaptation(); ui.bumpNews()
    await load()
  } catch { failed.value = true; confirming.value = false } finally { busy.value = false }
}
</script>

<template>
  <section class="tile adapt" :aria-label="$t('adapt.title')">
    <header>
      <h2>{{ $t('adapt.title') }}</h2>
      <button class="btn sm" :disabled="!state" @click="confirming = true">{{ $t('adapt.reset') }}</button>
    </header>
    <div class="body stack">
      <p class="muted small">{{ $t('adapt.intro') }}</p>
      <p v-if="done" class="banner" role="status">{{ $t('adapt.resetDone') }}</p>
      <div v-if="failed" class="state error" role="alert"><p>{{ $t('adapt.loadError') }}</p><button class="btn sm" @click="load">{{ $t('common.retry') }}</button></div>
      <div v-else-if="!state" class="stack"><div class="skeleton" /><div class="skeleton" style="width: 70%" /></div>
      <template v-else>
        <div class="cols">
          <div class="stack">
            <h3>{{ $t('adapt.topics') }}</h3>
            <div v-for="r in state.topics" :key="r.key" class="wrow">
              <span class="lab" :title="label(r, 'topic')">{{ label(r, 'topic') }}</span>
              <span class="bar"><i :style="{ width: pct(r.weight) + '%' }" :class="{ up: r.weight > 1.001, down: r.weight < 0.999 }" /><u :style="{ left: markerAt() + '%' }" /></span>
              <span class="val">{{ r.weight.toFixed(2) }}</span>
            </div>
          </div>
          <div class="stack">
            <h3>{{ $t('adapt.sources') }}</h3>
            <div v-for="r in state.sources" :key="r.key" class="wrow">
              <span class="lab" :title="label(r, 'source')">{{ label(r, 'source') }}</span>
              <span class="bar"><i :style="{ width: pct(r.weight) + '%' }" :class="{ up: r.weight > 1.001, down: r.weight < 0.999 }" /><u :style="{ left: markerAt() + '%' }" /></span>
              <span class="val">{{ r.weight.toFixed(2) }}</span>
            </div>
          </div>
        </div>
        <p class="small muted">{{ $t('adapt.legend', { min: state.params.min_weight, max: state.params.max_weight, initial: state.params.initial_weight }) }} · {{ $t('adapt.hidden', { n: state.hidden_count }, state.hidden_count) }}</p>

        <h3>{{ $t('adapt.signals') }}</h3>
        <p v-if="!state.events.length" class="muted small">{{ $t('adapt.noSignals') }}</p>
        <ul v-else class="log small">
          <li v-for="e in state.events" :key="e.id">
            <span class="badge">{{ $t('adapt.action.' + e.action) }}</span>
            <span class="grow">{{ e.title }} <span class="muted">· {{ $t('topics.' + e.topic) }} · {{ e.source }}</span></span>
            <span :class="e.deltas.topic >= 0 ? 'pos' : 'neg'">{{ sign(e.deltas.topic) }}</span>
            <span class="muted">{{ time(e.created_at) }}</span>
          </li>
        </ul>

        <button class="btn ghost sm" style="justify-self: start" :aria-expanded="showParams" @click="showParams = !showParams">{{ $t('adapt.params') }} {{ showParams ? '▲' : '▼' }}</button>
        <div v-if="showParams" class="small stack params">
          <p>{{ $t('adapt.pInitial', { n: state.params.initial_weight }) }}</p>
          <p>{{ $t('adapt.pDeltas') }}</p>
          <table>
            <thead><tr><th /><th>{{ $t('adapt.topics') }}</th><th>{{ $t('adapt.sources') }}</th></tr></thead>
            <tbody><tr v-for="(d, k) in state.params.deltas" :key="k"><td>{{ $t('adapt.action.' + k) }}</td><td>{{ sign(d.topic) }}</td><td>{{ sign(d.source) }}</td></tr></tbody>
          </table>
          <p>{{ $t('adapt.pDecay', { n: Math.round((1 - state.params.decay_per_day) * 100) }) }}</p>
          <p>{{ $t('adapt.pFresh', { n: state.params.freshness_half_life_hours }) }}</p>
          <p>{{ $t('adapt.pLang', { n: state.params.language_mismatch_factor }) }}</p>
          <p>{{ $t('adapt.pScore') }}</p>
        </div>
      </template>
    </div>
    <ConfirmDialog v-if="confirming" :title="$t('adapt.resetTitle')" :message="$t('adapt.resetMessage')" :confirm-label="$t('adapt.reset')" danger :busy="busy" @confirm="reset" @close="confirming = false" />
  </section>
</template>

<style scoped>
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
@media (max-width: 700px) { .cols { grid-template-columns: 1fr; } }
h3 { font-size: 0.95rem; }
.wrow { display: grid; grid-template-columns: minmax(120px, 1.5fr) 2fr 3em; gap: 8px; align-items: center; font-size: 0.88rem; }
.lab { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.bar { position: relative; height: 10px; background: #dbe4e7; border-radius: 6px; }
.bar i { position: absolute; left: 0; top: 0; bottom: 0; background: #7d9096; border-radius: 6px; transition: width 0.4s; }
.bar i.up { background: var(--teal); }
.bar i.down { background: var(--danger); }
.bar u { position: absolute; top: -3px; bottom: -3px; width: 2px; background: var(--ink); }
.val { text-align: right; font-variant-numeric: tabular-nums; }
.log { list-style: none; padding: 0; margin: 0; display: grid; gap: 6px; }
.log li { display: flex; gap: 8px; align-items: baseline; flex-wrap: wrap; }
.pos { color: var(--teal-dark); font-weight: 600; }
.neg { color: var(--danger); font-weight: 600; }
.params { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; }
.params table { border-collapse: collapse; }
.params th, .params td { padding: 2px 14px 2px 0; text-align: left; }
</style>
