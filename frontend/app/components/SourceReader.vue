<script setup lang="ts">
import { ChevronDown, ChevronUp, Search } from "lucide-vue-next"

const props = defineProps<{ text: string; phrase: string }>()
const query = ref(props.phrase)
const current = ref(0)
const highlight = ref<HTMLElement>()
const maximum = 1000
const hits = computed(() => {
  const term = query.value.trim()
  const matches: number[] = []
  if (!term) return matches
  // User input is a literal phrase. Bound the index for large documents and
  // create only one mark element, even when a common word occurs many times.
  const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
  for (const match of props.text.matchAll(new RegExp(escaped, "giu"))) {
    matches.push(match.index!)
    if (matches.length > maximum) break
  }
  return matches
})
const size = computed(() => Math.min(maximum, hits.value.length))
const index = computed(() => hits.value[current.value] ?? -1)
const end = computed(() => index.value + query.value.trim().length)

async function reveal() {
  await nextTick()
  highlight.value?.scrollIntoView({ block: "center" })
}
function step(direction: number) {
  if (!size.value) return
  current.value = (current.value + direction + size.value) % size.value
  reveal()
}
watch(
  () => props.phrase,
  (value) => (query.value = value),
)
watch([query, () => props.text], () => {
  current.value = 0
  if (query.value.trim()) reveal()
})
</script>
<template>
  <div class="reader">
    <div class="find-row">
      <label class="search-field">
        <Search :size="15" />
        <input
          v-model="query"
          type="search"
          maxlength="120"
          placeholder="在本篇中查找"
          aria-label="在本篇中查找"
          @keydown.enter.prevent="step($event.shiftKey ? -1 : 1)"
        />
      </label>
      <div v-if="query.trim()" class="row hits">
        <small role="status" class="mono">{{
          size ? `${current + 1} / ${size}${hits.length > maximum ? "+" : ""}` : "未找到"
        }}</small>
        <button class="icon-btn ghost" aria-label="上一处" :disabled="size < 2" @click="step(-1)">
          <ChevronUp :size="16" />
        </button>
        <button class="icon-btn ghost" aria-label="下一处" :disabled="size < 2" @click="step(1)">
          <ChevronDown :size="16" />
        </button>
      </div>
    </div>
    <p v-if="index < 0" class="prose">{{ text }}</p>
    <p v-else class="prose">
      {{ text.slice(0, index) }}<mark id="passage" ref="highlight">{{ text.slice(index, end) }}</mark
      >{{ text.slice(end) }}
    </p>
  </div>
</template>
<style scoped>
.find-row {
  display: flex;
  align-items: center;
  gap: 8px;
  position: sticky;
  top: 64px;
  padding: 9px 0;
  z-index: 1;
  border-block: 1px solid var(--line);
  background: var(--panel);
}
.find-row .search-field {
  min-width: 0;
  max-width: 380px;
}
.hits {
  gap: 2px;
  white-space: nowrap;
}
.hits button {
  width: 30px;
}
.prose {
  font-size: 16px;
  line-height: 2.1;
  padding: 16px 0;
}
mark {
  scroll-margin-top: clamp(145px, 35vh, 360px);
  background: var(--amber);
  color: #1f140c;
  box-shadow: 0 0 0 2px var(--amber);
  border-radius: 2px;
}
@media (max-width: 700px) {
  .find-row {
    top: 56px;
  }
  .search-field input {
    padding-right: 4px;
    font-size: 13px;
  }
}
</style>
