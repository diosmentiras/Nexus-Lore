<script setup lang="ts">
import { Clock3, FileText, History, Pencil, Plus, Search, X } from "lucide-vue-next"
import type { EntityItem, LoreEvent, ReviewItem } from "~/utils/lore"
const route = useRoute()
const { scope, base } = useWorkspace()
const review = ref(route.query.review === "1")
const editing = ref(route.query.new === "1")
const item = ref<LoreEvent>()
const search = ref(String(route.query.search || ""))
const entity = ref("")
const focusId = ref(String(route.query.event || ""))
const lower = ref<number | string>("")
const upper = ref<number | string>("")
const limit = ref(40)
const { data, refresh, error } = await useAsyncData(`chronicle-${scope.world_id}`, async () => {
  const [events, entities, queue] = await Promise.all([
    $fetch<LoreEvent[]>("/api/events", { query: scope }),
    $fetch<EntityItem[]>("/api/entities/catalog", { query: scope }),
    $fetch<ReviewItem[]>("/api/events/review", { query: scope }),
  ])
  return { events, entities, queue }
})
const byId = computed(() => new Map(data.value?.entities.map((entry) => [entry.id, entry.name])))
const queueById = computed(() => new Map(data.value?.queue.map((row) => [row.id, row])))
const pending = computed(
  () => data.value?.queue.filter((row) => ["pending", "stale"].includes(row.status)).length || 0,
)
const matchesFilters = computed(() =>
  (data.value?.events || []).filter((row) => {
    if (entity.value && !row.entity_ids.includes(entity.value)) return false
    return matches(
      [
        row.title,
        row.description,
        row.date,
        row.date_context,
        ...row.tags,
        ...row.entity_ids.map((id) => byId.value.get(id)),
      ].join(" "),
      search.value,
    )
  }),
)
const filtered = computed(() =>
  matchesFilters.value.filter((row) => {
    if (focusId.value && row.id !== focusId.value) return false
    const year = yearOf(row.date)
    if (lower.value !== "" && (year === null || year < Number(lower.value))) return false
    if (upper.value !== "" && (year === null || year > Number(upper.value))) return false
    return true
  }),
)

function reset() {
  focusId.value = ""
  lower.value = ""
  upper.value = ""
  entity.value = ""
  search.value = ""
  if (route.query.event || route.query.search) navigateTo(`${base}/chronicle`, { replace: true })
}
function showEditor(row?: LoreEvent) {
  item.value = row
  editing.value = true
}
function close() {
  editing.value = false
  item.value = undefined
  if (route.query.new) navigateTo(`${base}/chronicle`, { replace: true })
}
async function saved(id?: string) {
  const wasNew = !item.value
  close()
  if (!id || wasNew) reset()
  await refresh()
  if (id && wasNew) focusId.value = id
}
watch(
  () => route.query,
  (query) => {
    if (typeof query.event === "string") {
      review.value = false
      focusId.value = query.event
      lower.value = ""
      upper.value = ""
      search.value = ""
      entity.value = ""
    }
  },
)
watch([lower, upper, entity, search, focusId, review], () => {
  limit.value = 40
})
watch([search, entity], () => {
  if (search.value || entity.value) focusId.value = ""
})
function showChronicle() {
  review.value = false
  reset()
}
</script>

<template>
  <div>
    <header class="heading">
      <div>
        <h1>时间线</h1>
        <p>{{ data?.events.length || 0 }} 个事件 · {{ pending }} 条时间待确认</p>
      </div>
      <button class="btn primary" @click="showEditor()"><Plus :size="16" />新建事件</button>
    </header>
    <div v-if="error" class="notice error">
      无法读取时间线<button class="btn compact" @click="refresh()">重试</button>
    </div>
    <div v-else-if="data" class="stack">
      <div class="spread">
        <div class="segment">
          <button :aria-pressed="!review" @click="showChronicle"><History :size="15" />编年史</button>
          <button :aria-pressed="review" @click="review = true">
            <Clock3 :size="15" />时间确认 <span v-if="pending" class="warn">{{ pending }}</span>
          </button>
        </div>
        <div v-if="!review" class="tools">
          <label class="search-field"
            ><Search :size="16" /><input
              v-model="search"
              type="search"
              aria-label="搜索事件"
              placeholder="搜索事件、日期或标签"
          /></label>
          <select v-model="entity" aria-label="筛选参与者">
            <option value="">全部参与者</option>
            <option v-for="entry in data.entities" :key="entry.id" :value="entry.id">{{ entry.name }}</option>
          </select>
        </div>
      </div>
      <template v-if="review">
        <div v-if="!data.queue.length" class="empty panel">
          <Clock3 :size="32" /><strong>还没有相对时间</strong>
          <p>将事件时间写成「三年后」或「次日」，并在时间依据中注明锚点事件名。</p>
        </div>
        <p v-else class="muted">核对原始表述和锚点，确认后才会调整时间线顺序。已确认的日期可还原。</p>
        <TimeReview
          v-for="entry in data.queue.slice(0, limit)"
          :key="entry.id + entry.revision"
          :entry="entry"
          :events="data.events"
          @changed="refresh()"
        />
      </template>
      <template v-else>
        <div v-if="focusId" class="notice info spread">
          正在查看单个事件<button class="text-btn" @click="reset">查看完整时间线<X :size="14" /></button>
        </div>
        <TimelineTrack
          v-else-if="data.events.length"
          v-model:lower="lower"
          v-model:upper="upper"
          :events="matchesFilters"
        />
        <div v-if="filtered.length" class="timeline">
          <article v-for="event in filtered.slice(0, limit)" :key="event.id" class="event">
            <div class="date">
              <time>{{ event.date === "unknown" ? "时间未知" : event.date }}</time>
            </div>
            <div class="panel stack-sm">
              <div class="spread">
                <h3>{{ event.title }}</h3>
                <button
                  class="icon-btn ghost"
                  :aria-label="`编辑事件 ${event.title}`"
                  @click="showEditor(event)"
                >
                  <Pencil :size="15" />
                </button>
              </div>
              <p v-if="event.description" class="prose">{{ event.description }}</p>
              <p v-if="event.date_context" class="small">时间依据 · {{ event.date_context }}</p>
              <div v-if="queueById.has(event.id)" class="row">
                <button class="text-btn" @click="review = true">
                  <Clock3 :size="15" />
                  {{
                    { confirmed: "已确认", pending: "时间待确认", dismissed: "暂不采用", stale: "锚点需复核" }[
                      queueById.get(event.id)!.status
                    ]
                  }}
                  · {{ queueById.get(event.id)?.expression }}
                </button>
              </div>
              <div v-if="event.entity_ids.length || event.tags.length" class="tags">
                <NuxtLink
                  v-for="id in event.entity_ids"
                  :key="id"
                  :to="`${base}/lore/${id}`"
                  class="pill good"
                  no-prefetch
                  >{{ byId.get(id) || "失效引用" }}</NuxtLink
                >
                <span v-for="tag in event.tags" :key="tag" class="tag">{{ tag }}</span>
              </div>
              <div class="spread">
                <NuxtLink
                  v-if="event.source_document_id"
                  class="text-btn"
                  :to="`${base}/sources/${event.source_document_id}`"
                  no-prefetch
                  ><FileText :size="14" />核对来源</NuxtLink
                >
              </div>
              <details v-if="event.source_text">
                <summary>查看原文摘录</summary>
                <p class="prose">{{ event.source_text }}</p>
              </details>
            </div>
          </article>
        </div>
        <div v-else class="empty panel">
          <History :size="30" /><strong>{{
            data.events.length ? "没有匹配的事件" : "还没有时间线事件"
          }}</strong>
          <button v-if="data.events.length" class="text-btn" @click="reset">清空筛选</button>
          <p v-else>可以手工记录一个事件，或从来源文章中提取。</p>
        </div>
      </template>
      <button v-if="limit < (review ? data.queue.length : filtered.length)" class="btn" @click="limit += 40">
        查看更多
      </button>
    </div>
    <EventEditor
      v-if="editing && data"
      :item="item"
      :entities="data.entities"
      :entity-id="typeof route.query.entity === 'string' ? route.query.entity : undefined"
      :source-id="typeof route.query.source === 'string' ? route.query.source : undefined"
      @close="close"
      @saved="saved"
    />
  </div>
</template>

<style scoped>
.tools {
  width: min(480px, 100%);
}
.tools select {
  width: 160px;
}
.timeline {
  display: grid;
  gap: 18px;
}
.event {
  display: grid;
  grid-template-columns: 150px minmax(0, 1fr);
  gap: 20px;
  position: relative;
}
.event::before {
  position: absolute;
  left: 137px;
  width: 1px;
  top: 0;
  bottom: -18px;
  background: var(--line);
  content: "";
}
.event:last-child::before {
  bottom: 0;
}
.date {
  position: relative;
  font: 14px/1.6 var(--mono);
  color: var(--mint);
  padding: 22px 24px 0 0;
  overflow-wrap: anywhere;
}
.date::after {
  content: "";
  position: absolute;
  right: 8px;
  top: 28px;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--mint);
  box-shadow: 0 0 0 5px #203439;
}
.event .panel {
  padding: 15px 20px;
  gap: 7px;
}
.event h3 {
  flex: 1;
}
summary {
  color: var(--muted);
  cursor: pointer;
  font-size: 13px;
}
details p {
  margin-top: 10px;
}
@media (max-width: 720px) {
  .event {
    grid-template-columns: minmax(0, 1fr);
    gap: 8px;
  }
  .event::before {
    display: none;
  }
  .date {
    padding: 0 0 0 21px;
  }
  .date::after {
    left: 4px;
    top: 6px;
  }
  .event .panel {
    padding: 13px;
  }
  .tools {
    width: 100%;
  }
  .tools > .search-field {
    flex: 1;
    min-width: 140px;
  }
  .tools select {
    flex: 0 0 127px;
  }
}
</style>
