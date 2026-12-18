<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Article } from '../api'
import { intlLocale } from '../i18n'
import { useSession } from '../stores/session'
import { useUi } from '../stores/ui'

const emit = defineEmits<{ 'open-settings': [] }>()
const ui = useUi()
const session = useSession()
const { t } = useI18n()

const PAGE = 20                 // size of one page, not a limit on how many pages can be loaded
const RERANK_MAX = 300          // after a "like", this many already-loaded items are re-ranked in place
// Auto refresh: every 5 minutes. The interval can be overridden for tests with localStorage.newsRefreshMs.
const REFRESH_MS = Number(localStorage.getItem('newsRefreshMs')) || 5 * 60 * 1000

const topic = ref<string | null>(null)
const items = ref<Article[]>([])
let seen = new Set<string>()               // ids already in the list: nothing is ever shown twice
const nextCursor = ref<string | null>(null) // where "Show more" continues
const hasMore = ref(false)
const serverTime = ref<string | null>(null) // what "new since" means for the next refresh
const errors = ref<string[]>([])
const lastUpdated = ref<Date | null>(null)

const loadingFirst = ref(true)
const loadingMore = ref(false)
const refreshing = ref(false)
const firstFailed = ref(false)
const moreFailed = ref(false)
const refreshFailed = ref(false)

const open = ref<string | null>(null)
const marks = ref<Record<string, 'interesting' | 'not_interesting'>>({})
const toast = ref('')
const feedEl = ref<HTMLElement>()
let epoch = 0                               // a new list (filter changed) invalidates answers still on their way
let lastAttempt = Date.now()

const demo = computed(() => items.value.some((a) => a.demo))

function remember(list: Article[]) { list.forEach((a) => seen.add(a.id)) }
const unseen = (list: Article[]) => list.filter((a, i) => !seen.has(a.id) && list.findIndex((b) => b.id === a.id) === i)
const mergeErrors = (more: string[]) => { errors.value = [...new Set([...errors.value, ...more])] }

/** Loads the list from the start. `count` > PAGE re-creates a list of that size (used to re-rank after feedback). */
async function loadFirst(opts: { clear: boolean; count?: number } = { clear: true }) {
  const mine = ++epoch
  loadingFirst.value = true
  firstFailed.value = false
  moreFailed.value = false
  if (opts.clear) { items.value = []; seen = new Set(); hasMore.value = false; nextCursor.value = null; errors.value = [] }
  const want = opts.count ?? PAGE
  try {
    const collected: Article[] = []
    let cursor: string | null = null
    let stamp: string | null = null
    let errs: string[] = []
    let more = false
    for (;;) {
      const res = await api.news({ topic: topic.value, limit: Math.min(50, want - collected.length), cursor })
      if (mine !== epoch) return
      if (stamp === null) { stamp = res.server_time; errs = res.errors }
      collected.push(...res.items.filter((a) => !collected.some((c) => c.id === a.id)))
      cursor = res.next_cursor
      more = res.has_more
      if (!more || collected.length >= want) break
    }
    items.value = collected
    seen = new Set(collected.map((a) => a.id))
    nextCursor.value = cursor
    hasMore.value = more
    serverTime.value = stamp
    errors.value = errs
    lastUpdated.value = new Date()
    lastAttempt = Date.now()
    refreshFailed.value = false
  } catch {
    if (mine === epoch) firstFailed.value = true // an existing list stays as it is
  } finally {
    if (mine === epoch) loadingFirst.value = false
  }
}

/** "Show more": the next page goes to the END of the list. Items already shown are skipped. */
async function loadMore() {
  if (!hasMore.value || loadingMore.value || loadingFirst.value) return
  const mine = epoch
  loadingMore.value = true
  moreFailed.value = false
  try {
    for (let guard = 0; guard < 5; guard++) { // a page that only repeats shown items continues with the next one
      const res = await api.news({ topic: topic.value, limit: PAGE, cursor: nextCursor.value })
      if (mine !== epoch) return
      const fresh = unseen(res.items)
      items.value = [...items.value, ...fresh]
      remember(fresh)
      nextCursor.value = res.next_cursor
      hasMore.value = res.has_more
      mergeErrors(res.errors)
      if (fresh.length || !res.has_more) break
    }
  } catch {
    if (mine === epoch) moreFailed.value = true // what is loaded stays, the button turns into "Try again"
  } finally {
    if (mine === epoch) loadingMore.value = false
  }
}

/** Auto refresh: new stories are put on TOP, everything already loaded keeps its place. */
async function refresh() {
  if (refreshing.value || loadingFirst.value || !serverTime.value) return // never two identical requests at once
  const mine = epoch
  refreshing.value = true
  lastAttempt = Date.now()
  try {
    const res = await api.newsUpdates(serverTime.value, topic.value)
    if (mine !== epoch) return
    serverTime.value = res.server_time
    errors.value = res.errors
    refreshFailed.value = false
    lastUpdated.value = new Date()
    const fresh = unseen(res.items)
    if (fresh.length) await prepend(fresh)
  } catch {
    if (mine === epoch) refreshFailed.value = true // list untouched; the next tick tries again
  } finally {
    if (mine === epoch) refreshing.value = false
  }
}

async function prepend(fresh: Article[]) {
  // Remember where the first old card is. If the user has scrolled past the top of the feed, move the page by exactly the
  // height that was inserted above, so what they are reading does not jump. At the very top the new cards simply appear.
  const anchor = feedEl.value?.querySelector('li') ?? null
  const before = anchor?.getBoundingClientRect().top ?? 0
  items.value = [...fresh, ...items.value]
  remember(fresh)
  await nextTick()
  if (anchor && before < 0) window.scrollBy(0, anchor.getBoundingClientRect().top - before)
}

// filters / interests / sources / language changed: start a clean list
watch(() => [topic.value, ui.newsVersion, session.user?.language], () => loadFirst({ clear: true }), { immediate: true })
watch(() => session.user?.topics.join(','), () => { if (topic.value && !session.user?.topics.includes(topic.value)) topic.value = null })

let timer: number | undefined
function onVisible() {
  if (!document.hidden && Date.now() - lastAttempt >= REFRESH_MS) refresh() // tab was in the background: catch up
}
onMounted(() => {
  timer = window.setInterval(() => { if (!document.hidden) refresh() }, REFRESH_MS)
  document.addEventListener('visibilitychange', onVisible)
})
onBeforeUnmount(() => { // leaving the page, or losing access by age, stops the updates
  window.clearInterval(timer)
  document.removeEventListener('visibilitychange', onVisible)
  epoch++
})

const rtf = computed(() => new Intl.RelativeTimeFormat(intlLocale(), { numeric: 'auto' }))
function ago(iso: string) {
  const minutes = Math.round((new Date(iso).getTime() - Date.now()) / 60000)
  if (Math.abs(minutes) < 60) return rtf.value.format(minutes, 'minute')
  if (Math.abs(minutes) < 1440) return rtf.value.format(Math.round(minutes / 60), 'hour')
  return rtf.value.format(Math.round(minutes / 1440), 'day')
}
const fmt = (n: number) => n.toFixed(2)
const clock = (d: Date) => new Intl.DateTimeFormat(intlLocale(), { timeStyle: 'short' }).format(d)

async function send(a: Article, action: 'click' | 'interesting' | 'not_interesting') {
  try {
    await api.feedback({ action, article_id: a.id, title: a.title, topic: a.topic, source_id: a.source_id })
    ui.bumpAdaptation()
    if (action === 'click') return
    marks.value[a.id] = action
    toast.value = action === 'interesting' ? t('news.toastInteresting', { topic: t('topics.' + a.topic) }) : t('news.toastNot')
    if (action === 'not_interesting') items.value = items.value.filter((x) => x.id !== a.id)
    // The weights changed, so the order changes: re-rank the part of the list that is loaded.
    await loadFirst({ clear: false, count: Math.min(Math.max(PAGE, items.value.length), RERANK_MAX) })
  } catch { toast.value = t('errors.generic') }
}
</script>

<template>
  <section class="tile" :aria-label="$t('news.title')">
    <header>
      <h2>{{ $t('news.title') }}</h2>
      <span v-if="lastUpdated" class="small muted" data-test="updated">{{ refreshing ? $t('news.checking') : $t('news.updatedAt', { time: clock(lastUpdated) }) }}</span>
      <button class="btn sm" @click="emit('open-settings')">{{ $t('news.manage') }}</button>
      <button class="btn sm" :disabled="refreshing || loadingFirst" :aria-label="$t('news.refresh')" data-test="refresh" @click="refresh">↻</button>
    </header>
    <div class="body stack">
      <div class="chips" role="group" :aria-label="$t('news.topics')">
        <button class="chip" :class="{ on: topic === null }" :aria-pressed="topic === null" @click="topic = null">{{ $t('common.all') }}</button>
        <button v-for="tp in session.user!.topics" :key="tp" class="chip" :class="{ on: topic === tp }" :aria-pressed="topic === tp" @click="topic = tp">{{ $t('topics.' + tp) }}</button>
      </div>

      <p v-if="toast" class="banner" role="status">{{ toast }} <button class="btn ghost sm" @click="toast = ''">✕</button></p>
      <div v-if="demo" class="banner error" role="status">{{ $t('news.demoBanner') }}</div>
      <div v-if="errors.length" class="banner" role="status"><strong>{{ $t('news.unavailable') }}</strong> {{ errors.join('; ') }}<br /><span class="small">{{ $t('news.unavailableHint') }}</span></div>
      <p v-if="refreshFailed" class="banner" role="status" data-test="refresh-failed">{{ $t('news.refreshFailed') }}</p>

      <div v-if="firstFailed && !items.length" class="state error" role="alert"><p>{{ $t('news.loadError') }}</p><button class="btn sm" @click="loadFirst({ clear: true })">{{ $t('common.retry') }}</button></div>
      <p v-else-if="firstFailed" class="banner error" role="alert">{{ $t('news.loadError') }} <button class="btn sm" @click="loadFirst({ clear: false, count: items.length })">{{ $t('common.retry') }}</button></p>
      <div v-if="loadingFirst && !items.length" class="stack"><div v-for="i in 4" :key="i" class="stack"><div class="skeleton" style="height: 16px; width: 85%" /><div class="skeleton" style="width: 40%" /></div></div>
      <div v-else-if="!items.length && !firstFailed" class="state">
        <p>{{ $t('news.empty') }}</p>
        <button class="btn sm" @click="emit('open-settings')">{{ $t('news.manage') }}</button>
      </div>

      <div ref="feedEl">
        <TransitionGroup tag="ol" name="news" class="feed" :class="{ stale: loadingFirst && !!items.length }">
          <li v-for="a in items" :key="a.id" data-test="news-card">
            <div class="row small muted">
              <span class="badge">{{ $t('topics.' + a.topic) }}</span>
              <span v-if="a.demo" class="badge demo">DEMO</span>
              <strong style="color: var(--ink)">{{ a.source_name }}</strong><span>· {{ ago(a.published) }}</span>
            </div>
            <a :href="a.url" target="_blank" rel="noopener noreferrer" class="headline" @click="send(a, 'click')" @auxclick="send(a, 'click')">{{ a.title }}</a>
            <p v-if="a.summary" class="muted small summary">{{ a.summary }}</p>
            <div class="row">
              <button class="btn sm" :class="{ on: marks[a.id] === 'interesting' }" @click="send(a, 'interesting')">👍 {{ $t('news.interesting') }}</button>
              <button class="btn sm" @click="send(a, 'not_interesting')">🚫 {{ $t('news.notInteresting') }}</button>
              <span class="grow" />
              <button class="btn ghost sm" :aria-expanded="open === a.id" @click="open = open === a.id ? null : a.id">{{ $t('news.why') }}</button>
            </div>
            <div v-if="open === a.id" class="why small">
              <p><strong>{{ $t('news.whyTitle') }}</strong> {{ $t('news.whyIntro', { topic: $t('topics.' + a.topic) }) }}</p>
              <table>
                <tbody>
                  <tr><td>{{ $t('news.fTopic', { topic: $t('topics.' + a.topic) }) }}</td><td>× {{ fmt(a.topic_weight) }}</td></tr>
                  <tr><td>{{ $t('news.fSource', { source: a.source_name }) }}</td><td>× {{ fmt(a.source_weight) }}</td></tr>
                  <tr><td>{{ $t('news.fFresh') }}</td><td>× {{ a.freshness.toFixed(3) }}</td></tr>
                  <tr><td>{{ a.language_factor === 1 ? $t('news.fLangMatch') : $t('news.fLangMismatch') }}</td><td>× {{ fmt(a.language_factor) }}</td></tr>
                  <tr class="total"><td>{{ $t('news.fScore') }}</td><td>= {{ a.score.toFixed(4) }}</td></tr>
                </tbody>
              </table>
            </div>
          </li>
        </TransitionGroup>
      </div>

      <div v-if="items.length" class="more stack">
        <div v-if="loadingMore" class="stack"><div class="skeleton" style="height: 16px; width: 80%" /><div class="skeleton" style="width: 35%" /></div>
        <template v-else-if="hasMore">
          <p v-if="moreFailed" class="err" role="alert" data-test="more-failed">{{ $t('news.moreError') }}</p>
          <button class="btn" data-test="show-more" @click="loadMore">{{ moreFailed ? $t('common.retry') : $t('news.more') }}</button>
        </template>
        <p v-else class="muted small" data-test="end-of-list">{{ $t('news.end') }}</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.feed { list-style: none; margin: 0; padding: 0; display: grid; gap: 14px; transition: opacity 0.15s; overflow-anchor: none; }
.feed.stale { opacity: 0.55; }
.feed li { display: grid; gap: 6px; padding-bottom: 14px; border-bottom: 1px solid var(--line); }
.news-enter-active { transition: opacity 0.7s ease, transform 0.7s ease; }
.news-enter-from { opacity: 0; transform: translateY(-10px); }
.headline { font-size: 1.05rem; font-weight: 600; color: var(--ink); text-decoration: none; line-height: 1.3; }
.headline:hover { color: var(--teal-dark); text-decoration: underline; }
.summary { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.why { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; display: grid; gap: 6px; }
.why table { border-collapse: collapse; width: 100%; }
.why td { padding: 2px 0; }
.why td:last-child { text-align: right; font-variant-numeric: tabular-nums; }
.why .total td { border-top: 1px solid var(--line); font-weight: 700; padding-top: 4px; }
.more { justify-items: stretch; }
.more .btn { width: 100%; }
</style>
