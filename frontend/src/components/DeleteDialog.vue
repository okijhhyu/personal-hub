<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, type Occurrence } from '../api'
import { intlLocale } from '../i18n'
import { fromIso } from '../dates'
import Modal from './Modal.vue'

const props = defineProps<{ occurrence: Occurrence }>()
const emit = defineEmits<{ done: []; close: [] }>()
const { t } = useI18n()
const mode = ref<'this' | 'this_and_following' | 'all'>('this')
const busy = ref(false)
const error = ref('')
const when = new Intl.DateTimeFormat(intlLocale(), { dateStyle: 'full' }).format(fromIso(props.occurrence.date))

async function remove() {
  busy.value = true
  error.value = ''
  try {
    await api.deleteEvent(props.occurrence.event_id, props.occurrence.recurring ? mode.value : 'all', props.occurrence.date)
    emit('done')
  } catch { error.value = t('errors.generic') } finally { busy.value = false }
}
</script>

<template>
  <Modal :title="$t('event.deleteTitle')" @close="emit('close')">
    <p><strong>{{ occurrence.title }}</strong> · {{ when }}</p>
    <fieldset v-if="occurrence.recurring" class="stack" style="border: 0; padding: 0; margin: 0">
      <legend class="muted" style="margin-bottom: 6px">{{ $t('event.deleteWhich') }}</legend>
      <label class="row"><input v-model="mode" type="radio" value="this" /> {{ $t('event.deleteThis') }}</label>
      <label class="row"><input v-model="mode" type="radio" value="this_and_following" /> {{ $t('event.deleteFollowing') }}</label>
      <label class="row"><input v-model="mode" type="radio" value="all" /> {{ $t('event.deleteAll') }}</label>
    </fieldset>
    <p v-else class="muted">{{ $t('event.deleteSingle') }}</p>
    <p v-if="error" class="err" role="alert">{{ error }}</p>
    <template #footer>
      <button class="btn" @click="emit('close')">{{ $t('common.cancel') }}</button>
      <button class="btn danger" :disabled="busy" @click="remove">{{ $t('common.delete') }}</button>
    </template>
  </Modal>
</template>
