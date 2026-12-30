<script setup lang="ts">
import { Check, Trash2 } from "lucide-vue-next"
defineProps<{ problem: string; busy: boolean; disabled?: boolean; removeText?: string; label?: string }>()
const emit = defineEmits<{ close: []; remove: [] }>()
const confirming = ref(false)
</script>
<template>
  <div class="form-end wide">
    <p v-if="problem" role="alert" class="notice error">{{ problem }}</p>
    <template v-if="confirming">
      <p class="notice warning">{{ removeText }}</p>
      <button type="button" class="btn" :disabled="busy" @click="confirming = false">保留</button>
      <button type="button" class="btn destructive" :disabled="busy" @click="emit('remove')">确认删除</button>
    </template>
    <template v-else>
      <button
        v-if="removeText"
        class="btn destructive push"
        type="button"
        :disabled="busy"
        @click="confirming = true"
      >
        <Trash2 :size="15" />删除
      </button>
      <button class="btn ghost" type="button" :disabled="busy" @click="emit('close')">取消</button>
      <button class="btn primary" type="submit" :disabled="busy || disabled">
        <Check :size="16" />{{ busy ? "保存中…" : label || "保存" }}
      </button>
    </template>
  </div>
</template>
