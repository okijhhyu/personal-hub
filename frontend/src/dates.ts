/** Local-time date helpers. ISO strings are always YYYY-MM-DD in the user's own time zone. */
const pad = (n: number) => String(n).padStart(2, '0')
export const toIso = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
export const fromIso = (s: string) => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d) }
export const todayIso = () => toIso(new Date())
export const addDays = (iso: string, n: number) => { const d = fromIso(iso); d.setDate(d.getDate() + n); return toIso(d) }
export const sameMonth = (iso: string, year: number, month: number) => { const d = fromIso(iso); return d.getFullYear() === year && d.getMonth() === month }

/** Monday-first 6x7 grid for the month. */
export function monthGrid(year: number, month: number): string[] {
  const first = new Date(year, month, 1)
  const offset = (first.getDay() + 6) % 7
  const start = new Date(year, month, 1 - offset)
  return Array.from({ length: 42 }, (_, i) => toIso(new Date(start.getFullYear(), start.getMonth(), start.getDate() + i)))
}

export function daysUntilBirthday(birthIso: string, today = new Date()): number {
  const b = fromIso(birthIso)
  let next = new Date(today.getFullYear(), b.getMonth(), b.getDate())
  if (b.getMonth() === 1 && b.getDate() === 29 && next.getMonth() !== 1) next = new Date(today.getFullYear(), 1, 28)
  const t0 = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  if (next < t0) next = new Date(today.getFullYear() + 1, b.getMonth(), b.getDate())
  return Math.round((next.getTime() - t0.getTime()) / 86400000)
}

export const MIN_AGE = 12

/** Age from the full birth date (month and day count). null when the date is missing, in the future or implausible. */
export function ageOn(birthIso: string, today = new Date()): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(birthIso)) return null
  const b = fromIso(birthIso)
  const t0 = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  if (Number.isNaN(b.getTime()) || b > t0 || b.getFullYear() < 1900) return null
  let age = t0.getFullYear() - b.getFullYear()
  if (t0.getMonth() < b.getMonth() || (t0.getMonth() === b.getMonth() && t0.getDate() < b.getDate())) age--
  return age
}
export const isEligible = (birthIso: string) => (ageOn(birthIso) ?? -1) >= MIN_AGE
