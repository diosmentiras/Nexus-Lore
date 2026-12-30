<script setup lang="ts">
import { X } from "lucide-vue-next"

const props = defineProps<{ title: string; large?: boolean; busy?: boolean; description?: string }>()
const emit = defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement>()
const headingId = useId()
onMounted(() => dialog.value?.showModal())
onBeforeUnmount(() => dialog.value?.close())
function close() {
  if (!props.busy) emit("close")
}
</script>

<template>
  <dialog ref="dialog" :class="{ large }" :aria-labelledby="headingId" @cancel.prevent="close">
    <header class="spread">
      <div>
        <h2 :id="headingId">{{ title }}</h2>
        <p v-if="description" class="muted">{{ description }}</p>
      </div>
      <button type="button" class="icon-btn ghost" aria-label="关闭" :disabled="busy" @click="close">
        <X :size="19" />
      </button>
    </header>
    <div class="dialog-body"><slot /></div>
  </dialog>
</template>

<style scoped>
dialog {
  padding: 0;
  margin: auto;
  border: 1px solid #38475d;
  width: min(580px, calc(100vw - 28px));
  border-radius: 17px;
  background: var(--panel);
  color: var(--ink);
  box-shadow: 0 32px 120px #020409aa;
  max-height: 90dvh;
  overscroll-behavior: contain;
}
dialog.large {
  width: min(980px, calc(100vw - 28px));
}
dialog::backdrop {
  background: #02060cba;
  backdrop-filter: blur(6px);
}
header {
  flex-wrap: nowrap;
  padding: 18px 23px;
  border-bottom: 1px solid var(--line);
  position: sticky;
  top: 0;
  background: var(--panel);
  z-index: 2;
}
header p {
  margin-top: 4px;
  font-size: 13px;
}
.dialog-body {
  padding: 23px;
}
@media (max-width: 680px) {
  header,
  .dialog-body {
    padding: 16px;
  }
}
</style>
