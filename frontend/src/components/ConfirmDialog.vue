<script setup lang="ts">
import Modal from './Modal.vue'

defineProps<{ title: string; message: string; confirmLabel: string; danger?: boolean; busy?: boolean }>()
const emit = defineEmits<{ confirm: []; close: [] }>()
</script>

<template>
  <Modal :title="title" @close="emit('close')">
    <p>{{ message }}</p>
    <template #footer>
      <button class="btn" @click="emit('close')">{{ $t('common.cancel') }}</button>
      <button class="btn" :class="danger ? 'danger' : 'primary'" :disabled="busy" @click="emit('confirm')">{{ confirmLabel }}</button>
    </template>
  </Modal>
</template>
