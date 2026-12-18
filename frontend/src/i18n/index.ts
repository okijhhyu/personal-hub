import { createI18n } from 'vue-i18n'
import en from './en'
import ru from './ru'

export type Lang = 'en' | 'ru'
const saved = localStorage.getItem('lang')
const initial: Lang = saved === 'ru' || saved === 'en' ? saved : navigator.language.startsWith('ru') ? 'ru' : 'en'

// Russian has three plural forms: 1 день, 2 дня, 5 дней (choices are written as "one | few | many")
const ruPlural = (choice: number, choicesLength: number) => {
  if (choicesLength === 2) return choice === 1 ? 0 : 1
  const mod10 = choice % 10
  const mod100 = choice % 100
  if (mod10 === 1 && mod100 !== 11) return 0
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return 1
  return 2
}

export const i18n = createI18n({ legacy: false, locale: initial, fallbackLocale: 'en', messages: { en, ru }, pluralRules: { ru: ruPlural } })

export function setLocale(l: Lang) {
  i18n.global.locale.value = l
  localStorage.setItem('lang', l)
}
export const intlLocale = () => (i18n.global.locale.value === 'ru' ? 'ru-RU' : 'en-GB')
