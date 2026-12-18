<script setup lang="ts">
import { useSession } from '../stores/session'

const emit = defineEmits<{ 'open-settings': [] }>()
const session = useSession()
</script>

<template>
  <section class="tile restricted" :aria-label="$t('access.title', { n: session.user!.min_age })">
    <header><h2>{{ $t('access.title', { n: session.user!.min_age }) }}</h2></header>
    <div class="body stack">
      <p>{{ session.user!.access === 'birth_date_required' ? $t('access.birthRequired') : $t('access.text', { n: session.user!.min_age }) }}</p>
      <button class="btn primary" style="justify-self: start" @click="emit('open-settings')">{{ $t('access.update') }}</button>
    </div>
  </section>
</template>
