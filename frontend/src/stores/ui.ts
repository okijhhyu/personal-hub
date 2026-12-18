import { defineStore } from 'pinia'
import { ref } from 'vue'
import { todayIso } from '../dates'

/** State shared between tiles: the selected day drives calendar agenda, habits, horoscope and tarot. */
export const useUi = defineStore('ui', () => {
  const selectedDay = ref(todayIso())
  const adaptationVersion = ref(0) // bump -> adaptation tile reloads
  const newsVersion = ref(0)       // bump -> news tile reloads (interests or sources changed)
  const calendarVersion = ref(0)
  return {
    selectedDay, adaptationVersion, newsVersion, calendarVersion,
    bumpAdaptation: () => adaptationVersion.value++,
    bumpNews: () => newsVersion.value++,
    bumpCalendar: () => calendarVersion.value++,
  }
})
