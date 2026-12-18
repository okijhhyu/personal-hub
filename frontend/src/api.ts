export interface User {
  id: number; email: string; name: string; birth_date: string; country: string; language: 'en' | 'ru'
  topics: string[]; source_ids: string[]; age: number; zodiac: string
  access: 'ok' | 'age_restricted' | 'birth_date_required'; min_age: number
}
export interface Source { id: string; name: string; url: string; topic: string; lang: string }
export interface Catalog { topics: string[]; sources: Source[]; countries: string[] }
export interface Occurrence {
  event_id: number; date: string; title: string; notes: string; color: string; all_day: boolean
  start_time: string | null; end_time: string | null; recurring: boolean; group_id: string | null
}
export interface CalendarData {
  occurrences: Occurrence[]; holidays: { date: string; name: string }[]; birthdays: { date: string; age: number }[]
}
export interface EventInput {
  title: string; notes: string; color: string; all_day: boolean; start_time: string | null; end_time: string | null
  freq: 'none' | 'daily' | 'weekly' | 'monthly' | 'yearly'; interval: number; byweekday: number[] | null
  until: string | null; count: number | null
}
export interface EventFull extends EventInput { id: number; start_date: string; group_id: string | null }
export interface Habit { id: number; name: string; color: string; streak: number; total_done: number; done_dates: string[] }
export interface Article {
  id: string; title: string; url: string; summary: string; published: string; source_id: string; source_name: string
  topic: string; score: number; topic_weight: number; source_weight: number; freshness: number; language_factor: number; demo: boolean
}
export interface NewsData {
  items: Article[]; errors: string[]; sample_sources: string[]
  next_cursor: string | null; has_more: boolean; server_time: string
}
export interface Telegram { id: number; username: string; topic: string }
export interface WeightRow { key: string; name?: string; weight: number; initial: number }
export interface AdaptationState {
  params: {
    initial_weight: number; min_weight: number; max_weight: number; decay_per_day: number
    freshness_half_life_hours: number; language_mismatch_factor: number
    deltas: Record<string, { topic: number; source: number }>
  }
  topics: WeightRow[]; sources: WeightRow[]; hidden_count: number
  events: { id: number; action: string; title: string; topic: string; source: string; deltas: { topic: number; source: number }; created_at: string }[]
}
export interface Horoscope {
  sign: string; summary: string; love: string; work: string; energy: string; element_note: string
  lucky_number: number; lucky_color: string
}
export interface DayInfo { date: string; disclaimer: string; horoscope: Horoscope; affirmation: string }
export interface TarotCard { slot: number; card_id: number; name: string; meaning: string; reversed: boolean; reversed_note: string | null }
export interface TarotState { date: string; slots: number; disclaimer: string; drawn: TarotCard | null }
export interface DiceRoll { sides: number; result: number; created_at: string }

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) { super(message) }
}

let token: string | null = localStorage.getItem('token')
let onUnauthorized: () => void = () => {}
export const setToken = (t: string | null) => {
  token = t
  if (t) localStorage.setItem('token', t); else localStorage.removeItem('token')
}
export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn }
let onAgeBlocked: () => void = () => {}
export const setAgeBlockedHandler = (fn: () => void) => { onAgeBlocked = fn }
export const hasToken = () => !!token

function detailToText(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((d) => (d?.msg ?? String(d)).replace(/^Value error, /, '')).join('; ')
  return 'Request failed'
}

async function req<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch('/api' + path, {
      method,
      headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'network')
  }
  if (res.status === 401 && token) onUnauthorized()
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    const code = typeof data.detail === 'object' && data.detail && !Array.isArray(data.detail) ? String(data.detail.code ?? '') : undefined
    if (res.status === 403 && code) onAgeBlocked() // the profile changed elsewhere: re-read it so the sections hide themselves
    throw new ApiError(res.status, code || detailToText(data.detail), code)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}

const get = <T>(p: string) => req<T>('GET', p)
const post = <T>(p: string, b?: unknown) => req<T>('POST', p, b ?? {})
const patch = <T>(p: string, b: unknown) => req<T>('PATCH', p, b)
const del = <T>(p: string) => req<T>('DELETE', p)

export const api = {
  catalog: () => get<Catalog>('/meta/catalog'),
  register: (b: unknown) => post<{ access_token: string; user: User }>('/auth/register', b),
  login: (b: unknown) => post<{ access_token: string; user: User }>('/auth/login', b),
  profile: () => get<User>('/profile'),
  updateProfile: (b: unknown) => patch<User>('/profile', b),
  calendar: (from: string, to: string) => get<CalendarData>(`/calendar?from=${from}&to=${to}`),
  createEvents: (b: unknown) => post<EventFull[]>('/events', b),
  getEvent: (id: number) => get<EventFull>(`/events/${id}`),
  updateEvent: (id: number, b: unknown) => patch<EventFull>(`/events/${id}`, b),
  deleteEvent: (id: number, mode: string, date?: string) =>
    del<{ deleted: string }>(`/events/${id}?mode=${mode}${date ? `&date=${date}` : ''}`),
  clearDays: (dates: string[]) => post<{ removed: number }>('/calendar/clear-days', { dates }),
  habits: () => get<Habit[]>('/habits'),
  createHabit: (name: string, color: string) => post<Habit>('/habits', { name, color }),
  toggleHabit: (id: number, day: string) => post<Habit>(`/habits/${id}/toggle`, { day }),
  deleteHabit: (id: number) => del<void>(`/habits/${id}`),
  news: (p: { topic?: string | null; limit?: number; cursor?: string | null } = {}) => {
    const q = new URLSearchParams()
    if (p.topic) q.set('topic', p.topic)
    if (p.limit) q.set('limit', String(p.limit))
    if (p.cursor) q.set('cursor', p.cursor)
    return get<NewsData>('/news' + (q.size ? `?${q}` : ''))
  },
  newsUpdates: (since: string, topic?: string | null) => {
    const q = new URLSearchParams({ since })
    if (topic) q.set('topic', topic)
    return get<NewsData>(`/news/updates?${q}`)
  },
  feedback: (b: unknown) => post<{ applied: { topic: number; source: number } }>('/news/feedback', b),
  telegram: () => get<Telegram[]>('/telegram'),
  addTelegram: (username: string, topic: string) => post<Telegram>('/telegram', { username, topic }),
  deleteTelegram: (id: number) => del<void>(`/telegram/${id}`),
  adaptation: () => get<AdaptationState>('/adaptation'),
  resetAdaptation: () => post<void>('/adaptation/reset'),
  daily: () => get<{ fact: string; tip: string }>('/fun/daily'),
  dayInfo: (date: string) => get<DayInfo>(`/fun/day?date=${date}`),
  tarot: (date: string) => get<TarotState>(`/fun/tarot?date=${date}`),
  drawTarot: (day: string, slot: number) =>
    post<{ already_drawn: boolean; drawn: TarotCard }>('/fun/tarot/draw', { day, slot }),
  rollDice: (sides: number) => post<DiceRoll>('/fun/dice/roll', { sides }),
  diceHistory: () => get<DiceRoll[]>('/fun/dice/history'),
}
