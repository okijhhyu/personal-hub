<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";

const props = withDefaults(
  defineProps<{
    title: string;
    visible?: boolean;
  }>(),
  {
    visible: true,
  },
);
const emit = defineEmits<{ close: [] }>();
const box = ref<HTMLElement>();
const previous = document.activeElement as HTMLElement | null;

function onKey(e: KeyboardEvent) {
  if (e.key === "Escape") emit("close");
}
onMounted(() => {
  document.addEventListener("keydown", onKey);
  box.value
    ?.querySelector<HTMLElement>("input, select, button, textarea")
    ?.focus();
});
onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKey);
  previous?.focus?.();
});
</script>

<template>
  <Teleport to="body">
    <div class="overlay" @mousedown.self="emit('close')" v-show="visible">
      <div
        ref="box"
        class="modal"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
      >
        <header>
          <h2>{{ title }}</h2>
          <button
            class="btn ghost sm"
            :aria-label="$t('common.close')"
            @click="emit('close')"
          >
            ✕
          </button>
        </header>
        <div class="body"><slot /></div>
        <footer v-if="$slots.footer"><slot name="footer" /></footer>
      </div>
    </div>
  </Teleport>
</template>
