<script setup lang="ts">
import { ArrowLeft, ArrowUpRight, BookOpen, Clock3, Pencil, Plus, Sparkles } from "lucide-vue-next"
import type { EntityItem, LoreEvent, SourceDoc } from "~/utils/lore"
const { scope, base } = useWorkspace()
const route = useRoute()
const id = String(route.params.documentId)
const phrase = computed(() => (typeof route.query.q === "string" ? route.query.q.slice(0, 120) : ""))
const editing = ref(false)
const extracting = ref(false)
const { data, error, refresh } = await useAsyncData(`source-${scope.world_id}-${id}`, async () => {
  const [document, entities, events] = await Promise.all([
    $fetch<SourceDoc>(`/api/documents/${id}`, { query: scope }),
    $fetch<EntityItem[]>("/api/entities/catalog", { query: { ...scope, source_document_id: id } }),
    $fetch<LoreEvent[]>("/api/events", { query: { ...scope, source_document_id: id } }),
  ])
  return {
    document,
    entities: entities.map((item) => ({ id: item.id, name: item.name, type: item.entity_type })),
    events: events.map((row) => ({ id: row.id, title: row.title, date: row.date })),
  }
})
const doc = computed(() => data.value?.document)
function saved() {
  editing.value = false
  refresh()
}
</script>

<template>
  <div>
    <NuxtLink class="back-link" :to="{ path: `${base}/sources`, query: phrase ? { q: phrase } : {} }"
      ><ArrowLeft :size="16" />返回来源文章</NuxtLink
    >
    <div v-if="error" class="notice error">
      {{ errorText(error, "文章加载失败") }}<button class="btn" @click="refresh()">重试</button>
    </div>
    <template v-if="data && doc">
      <div class="heading">
        <div class="title">
          <div class="tags">
            <span class="pill" :class="doc.status">{{ statusLabel(doc.status) }}</span>
            <small>{{ doc.source_site || "本地资料" }} · 更新于 {{ formatDate(doc.updated_at) }}</small>
          </div>
          <h1>{{ doc.title }}</h1>
          <p v-if="doc.analysis_summary">{{ doc.analysis_summary }}</p>
        </div>
        <div class="actions">
          <a v-if="asUrl(doc.url)" class="btn" :href="asUrl(doc.url)" rel="noreferrer" target="_blank"
            >原文<ArrowUpRight :size="15"
          /></a>
          <button class="btn" @click="editing = true">
            <Pencil :size="15" />{{ doc.status === "missing" ? "补充正文" : "编辑来源" }}
          </button>
          <button v-if="doc.status !== 'missing'" class="btn primary" @click="extracting = true">
            <Sparkles :size="16" />AI 提取
          </button>
        </div>
      </div>
      <div class="reading">
        <article class="panel">
          <div class="section-heading">
            <h2>归档正文</h2>
            <small>{{ num(doc.content.length) }} 字符</small>
          </div>
          <p v-if="doc.status === 'missing'" class="notice warning">
            此来源还没有正文。可点击「补充正文」录入资料。
          </p>
          <SourceReader v-else :text="doc.content" :phrase="phrase" />
        </article>
        <aside class="stack">
          <div class="panel stack-sm">
            <h2>来源信息</h2>
            <p class="muted">目录分区 · {{ doc.meta.catalog_section || doc.meta.document_kind || "未分类" }}</p>
            <p class="muted">日期标记 · {{ doc.meta.date_markers?.length || 0 }} 个</p>
          </div>
          <section class="panel">
            <h2 class="panel-title"><BookOpen :size="17" />相关设定 · {{ data.entities.length }}</h2>
            <NuxtLink
              v-for="entry in data.entities"
              :key="entry.id"
              :to="`${base}/lore/${entry.id}`"
              no-prefetch
              class="data-row"
            >
              <span class="pill" :class="entry.type">{{ entityLabels[entry.type] }}</span><span
                class="ellipsis"
                >{{ entry.name }}</span
              >
            </NuxtLink>
            <NuxtLink class="text-btn" :to="`${base}/lore?source=${id}&new=1`"
              ><Plus :size="15" />从此来源新建设定</NuxtLink
            >
          </section>
          <section class="panel">
            <h2 class="panel-title"><Clock3 :size="17" />相关事件 · {{ data.events.length }}</h2>
            <NuxtLink
              v-for="entry in data.events"
              :key="entry.id"
              :to="`${base}/chronicle?event=${entry.id}`"
              no-prefetch
              class="data-row"
            >
              <span class="data-copy"
                ><small>{{ entry.date }}</small
                ><strong>{{ entry.title }}</strong></span
              >
            </NuxtLink>
            <NuxtLink class="text-btn" :to="`${base}/chronicle?source=${id}&new=1`"
              ><Plus :size="15" />从此来源新建事件</NuxtLink
            >
          </section>
        </aside>
      </div>
      <SourceEditor
        v-if="editing"
        :item="doc"
        @close="editing = false"
        @saved="saved"
        @deleted="navigateTo(base + '/sources')"
      />
      <AiExtractPanel v-if="extracting" :source="doc" @close="extracting = false" @saved="refresh()" />
    </template>
  </div>
</template>
<style scoped>
.title {
  flex: 1;
  min-width: min(260px, 100%);
}
.title h1 {
  margin-top: 9px;
}
.reading {
  display: grid;
  grid-template-columns: minmax(0, 2.4fr) minmax(265px, 1fr);
  gap: 18px;
  align-items: start;
}
.data-row {
  padding: 9px 0;
}
.text-btn {
  margin-top: 10px;
}
@media (max-width: 970px) {
  .reading {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
