<script setup lang="ts">
import { ArrowRight, Check, Clock3, FileText, RotateCcw } from "lucide-vue-next"
import type { LoreEvent, ReviewItem } from "~/utils/lore"
const props = defineProps<{ entry: ReviewItem; events: LoreEvent[] }>()
const emit = defineEmits<{ changed: [] }>()
const { scope, base } = useWorkspace()
const { busy, problem, run } = useEditor()
const available = computed(() =>
  props.events.filter((item) => item.id !== props.entry.id && yearOf(item.date) !== null),
)
const states = { pending: "待确认", confirmed: "已确认", dismissed: "已忽略", stale: "需复核" }
const actionable = computed(() => ["pending", "stale"].includes(props.entry.status))
const anchorId = ref(props.entry.anchor_id || "")
const manual = ref("")
const suggested = ref(props.entry.suggested_date)
const checking = ref(false)
watch(anchorId, async (id, _, onCleanup) => {
  const abort = new AbortController()
  onCleanup(() => abort.abort())
  suggested.value = null
  problem.value = ""
  checking.value = Boolean(id)
  if (!id) return
  try {
    const value = await $fetch<{ suggested_date: string | null }>(`/api/events/${props.entry.id}/suggest`, {
      query: { ...scope, anchor_id: id },
      signal: abort.signal,
    })
    if (!abort.signal.aborted) suggested.value = value.suggested_date
  } catch (err) {
    if (!abort.signal.aborted) problem.value = errorText(err)
  } finally {
    if (!abort.signal.aborted) checking.value = false
  }
})

function decide(action: "confirm" | "dismiss" | "reopen") {
  run(async () => {
    await $fetch(`/api/events/${props.entry.id}/review`, {
      method: "PATCH",
      query: scope,
      body: {
        action,
        anchor_id: anchorId.value || null,
        date: manual.value.trim() || null,
        revision: props.entry.revision,
      },
    })
    emit("changed")
  })
}
</script>
<template>
  <article class="panel stack">
    <div class="spread">
      <h3 class="row"><Clock3 :size="17" class="accent" />{{ entry.title }}</h3>
      <span class="pill" :class="actionable ? 'warning' : 'good'">{{ states[entry.status] }}</span>
    </div>
    <div class="stack-sm">
      <div class="expression">
        <strong>{{ entry.expression }}</strong><ArrowRight :size="16" />
        <strong class="accent">{{ actionable ? manual || suggested || "尚待推算" : entry.date }}</strong>
      </div>
      <p v-if="entry.date_context" class="muted">原文依据 · {{ entry.date_context }}</p>
      <p class="small">
        {{ entry.reason }}<span v-if="entry.status === 'stale'"> · 原确认时间 {{ entry.date }}</span>
      </p>
      <p v-if="entry.anchor_title && !actionable">锚点 · {{ entry.anchor_title }}（{{ entry.anchor_date }}）</p>
    </div>
    <div v-if="actionable" class="form-grid">
      <label
        >锚点事件<select v-model="anchorId" :disabled="busy" aria-label="锚点事件">
          <option value="">手动指定日期</option>
          <option v-for="event in available" :key="event.id" :value="event.id">
            {{ event.date }} · {{ event.title }}
          </option>
        </select></label
      >
      <label
        >手动日期（可覆盖推算结果）<input
          v-model="manual"
          :placeholder="suggested || '例如，1891-04-16'"
          maxlength="50"
          :disabled="busy"
      /></label>
    </div>
    <p v-if="problem" class="notice error" role="alert">{{ problem }}</p>
    <div class="spread">
      <NuxtLink
        v-if="entry.source_document_id"
        class="text-btn"
        :to="`${base}/sources/${entry.source_document_id}`"
        ><FileText :size="15" />核对来源</NuxtLink
      >
      <span v-else />
      <div v-if="actionable" class="actions">
        <button class="btn ghost" :disabled="busy" @click="decide('dismiss')">暂不采用</button>
        <button
          class="btn primary"
          :disabled="busy || checking || (!manual.trim() && !suggested)"
          @click="decide('confirm')"
        >
          <Check :size="15" />确认时间
        </button>
      </div>
      <button v-else class="btn" :disabled="busy" @click="decide('reopen')">
        <RotateCcw :size="16" />还原并重审
      </button>
    </div>
  </article>
</template>

<style scoped>
.expression {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 17px;
  overflow-wrap: anywhere;
}
</style>
