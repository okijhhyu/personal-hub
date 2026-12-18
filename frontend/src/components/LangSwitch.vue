<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useSession } from '../stores/session'
import type { Lang } from '../i18n'

const { locale } = useI18n()
const session = useSession()
const langs: Lang[] = ['en', 'ru']
</script>

<template>
  <div class="chips" role="group" :aria-label="$t('nav.language')">
    <button v-for="l in langs" :key="l" class="chip" :class="{ on: locale === l }" :aria-pressed="locale === l" @click="session.switchLanguage(l)">
      {{ l.toUpperCase() }}
    </button>
  </div>
</template>
