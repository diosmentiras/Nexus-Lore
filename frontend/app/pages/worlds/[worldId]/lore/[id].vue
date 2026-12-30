<script setup lang="ts">
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Clock3,
  FileText,
  Link2,
  Pencil,
  Plus,
  Quote,
  UserRound,
  Users,
} from "lucide-vue-next"
import type { EntityItem, LoreEntity, LoreEvent, Relation, SourceChoice } from "~/utils/lore"
const { scope, base, world } = useWorkspace()
const id = String(useRoute().params.id)
const editing = ref(false)
const relation = ref<Relation>()
const adding = ref(false)
const { data, refresh, error } = await useAsyncData(`lore-${scope.world_id}-${id}`, async () => {
  const entity = await $fetch<LoreEntity>(`/api/entities/${id}`, { query: scope })
  const [entities, documents, relations, events] = await Promise.all([
    $fetch<EntityItem[]>("/api/entities/catalog", { query: scope }),
    $fetch<SourceChoice[]>("/api/documents/choices", { query: scope }),
    $fetch<Relation[]>("/api/relations", { query: scope }),
    $fetch<LoreEvent[]>("/api/events", { query: { ...scope, entity_id: id } }),
  ])
  return {
    entity,
    entities,
    documents,
    relations: relations.filter((rel) => rel.source_id === id || rel.target_id === id),
    events,
  }
})
const item = computed(() => data.value?.entity)
const profile = computed(() => item.value?.meta?.profile)
const details = computed(() =>
  Object.entries(characterFields).flatMap(([field, title]) => {
    const value = item.value?.meta?.character?.[field as keyof typeof characterFields]
    return value ? [{ title, value }] : []
  }),
)
const names = computed(() => new Map(data.value?.entities.map((entry) => [entry.id, entry.name])))
const documents = computed(() => new Map(data.value?.documents.map((entry) => [entry.id, entry])))
const stories = computed(() =>
  Array.isArray(item.value?.meta.stories)
    ? item.value.meta.stories.filter((row) => row && typeof row === "object")
    : [],
)
const source = computed(() => documents.value.get(item.value?.source_document_id || ""))
const members = computed(() =>
  item.value?.entity_type === "faction" ? data.value?.entities.filter((entry) => entry.faction_id === id) : [],
)
const evidence = computed(() =>
  Array.isArray(profile.value?.evidence)
    ? profile.value.evidence.filter((row) => row && typeof row === "object")
    : [],
)
const companions = computed(() =>
  Array.isArray(profile.value?.co_entities)
    ? profile.value.co_entities.filter((entry) => entry && names.value.has(entry.id))
    : [],
)
function showRelation(row?: Relation) {
  relation.value = row
  adding.value = true
}
function saved() {
  editing.value = false
  adding.value = false
  refresh()
}
</script>

<template>
  <div>
    <NuxtLink :to="`${base}/lore`" class="back-link"><ArrowLeft :size="16" />返回设定库</NuxtLink>
    <div v-if="error" class="notice error">
      {{ errorText(error, "设定读取失败") }}<button class="btn" @click="refresh()">重试</button>
    </div>
    <template v-if="data && item">
      <div class="heading">
        <div class="title">
          <div class="tags">
            <span class="pill" :class="item.entity_type">{{ entityLabels[item.entity_type] }}</span>
            <span v-if="item.extracted_by_ai" class="tag">AI 提取</span>
          </div>
          <h1>{{ item.name }}</h1>
          <p v-if="item.summary">{{ item.summary }}</p>
        </div>
        <button class="btn primary" @click="editing = true"><Pencil :size="15" />编辑设定</button>
      </div>
      <div class="columns">
        <div class="stack">
          <section v-if="item.entity_type === 'character' && details.length" class="panel">
            <h2 class="panel-title"><UserRound :size="17" />人物小传</h2>
            <dl>
              <template v-for="field in details" :key="field.title"
                ><dt>{{ field.title }}</dt>
                <dd class="prose">{{ field.value }}</dd></template
              >
            </dl>
          </section>
          <section
            v-if="item.background || item.meta.canonical_name || item.meta.adaptation || item.date"
            class="panel"
          >
            <h2 class="panel-title"><BookOpen :size="17" />设定档案</h2>
            <dl v-if="item.meta.canonical_name || item.meta.adaptation || item.date">
              <template v-if="item.meta.canonical_name"
                ><dt>原型</dt>
                <dd>
                  <a
                    v-if="asUrl(item.meta.canonical_url)"
                    :href="asUrl(item.meta.canonical_url)"
                    target="_blank"
                    rel="noreferrer"
                    >{{ item.meta.canonical_name }} <ArrowUpRight :size="14"
                  /></a>
                  <span v-else>{{ item.meta.canonical_name }}</span>
                </dd></template
              >
              <template v-if="item.meta.adaptation"
                ><dt>当前版本</dt>
                <dd>{{ item.meta.adaptation }}</dd></template
              >
              <template v-if="item.date"
                ><dt>时间</dt>
                <dd>{{ item.date }} {{ item.date_context }}</dd></template
              >
            </dl>
            <p v-if="item.background" class="prose">{{ item.background }}</p>
          </section>
          <section class="panel">
            <div class="section-heading">
              <h2 class="row"><Link2 :size="18" class="accent" />关联设定</h2>
              <button class="text-btn" @click="showRelation()"><Plus :size="15" />新建关系</button>
            </div>
            <div v-for="rel in data.relations" :key="rel.id" class="data-row">
              <div class="data-copy">
                <div class="direction">
                  <NuxtLink v-if="rel.source_id !== id" :to="`${base}/lore/${rel.source_id}`">{{
                    names.get(rel.source_id)
                  }}</NuxtLink><span v-else>{{ item.name }}</span> <ArrowRight :size="15" /><span
                    class="pill"
                    >{{ relationLabels[rel.relation_type] }}</span
                  ><ArrowRight :size="15" />
                  <NuxtLink v-if="rel.target_id !== id" :to="`${base}/lore/${rel.target_id}`">{{
                    names.get(rel.target_id)
                  }}</NuxtLink><span v-else>{{ item.name }}</span>
                </div>
                <p v-if="rel.label || rel.date_start || rel.date_end" class="small">
                  {{ rel.label }}
                  <span v-if="rel.date_start || rel.date_end"
                    >{{ rel.date_start || "…" }} 至 {{ rel.date_end || "…" }}</span
                  >
                  <NuxtLink v-if="rel.source_document_id" :to="`${base}/sources/${rel.source_document_id}`">
                    · 来源</NuxtLink
                  >
                </p>
              </div>
              <button class="icon-btn ghost" aria-label="编辑关系" @click="showRelation(rel)">
                <Pencil :size="15" />
              </button>
            </div>
            <p v-if="!data.relations.length" class="muted">
              尚无独立关系。可在这里记录盟友、敌对、归属等关系。
            </p>
            <p v-if="members?.length" class="actions">
              所属成员
              <NuxtLink v-for="entry in members" :key="entry.id" class="tag" :to="`${base}/lore/${entry.id}`">{{
                entry.name
              }}</NuxtLink>
            </p>
          </section>
          <section class="panel">
            <div class="section-heading">
              <h2 class="row"><Clock3 :size="18" class="accent" />参与事件</h2>
              <NuxtLink :to="`${base}/chronicle?new=1&entity=${id}`" class="text-btn"
                ><Plus :size="15" />新建事件</NuxtLink
              >
            </div>
            <NuxtLink
              v-for="event in data.events"
              :key="event.id"
              :to="`${base}/chronicle?event=${event.id}`"
              class="data-row"
            >
              <span class="mono small">{{ event.date }}</span>
              <div class="data-copy">
                <strong>{{ event.title }}</strong>
              </div>
              <ArrowUpRight :size="15" />
            </NuxtLink>
            <p v-if="!data.events.length" class="muted">还未关联时间线事件。</p>
          </section>
          <section v-if="evidence.length || item.source_text" class="panel stack-sm">
            <h2 class="panel-title"><Quote :size="17" />正文依据</h2>
            <blockquote v-if="item.source_text" class="prose">{{ item.source_text }}</blockquote>
            <div v-for="(entry, i) in evidence" :key="i">
              <NuxtLink
                v-if="entry.document_id && documents.has(entry.document_id)"
                :to="`${base}/sources/${entry.document_id}`"
                class="accent"
                >{{ entry.title }}</NuxtLink
              >
              <a v-else-if="asUrl(entry.url)" :href="asUrl(entry.url)" target="_blank" rel="noreferrer"
                >{{ entry.title }} ↗</a
              >
              <span v-else>{{ entry.title }}</span><small v-if="entry.matched_alias">
                · {{ entry.matched_alias }}</small
              >
              <blockquote class="prose">{{ entry.excerpt }}</blockquote>
            </div>
          </section>
          <section v-if="stories.length" class="panel">
            <h2 class="panel-title"><FileText :size="17" />承载故事 · {{ stories.length }}</h2>
            <div v-for="(story, i) in stories" :key="i" class="data-row">
              <div class="data-copy">
                <NuxtLink
                  v-if="story.document_id && documents.has(story.document_id)"
                  :to="`${base}/sources/${story.document_id}`"
                  >{{ story.title }}</NuxtLink
                >
                <span v-else>{{ story.title }}</span>
                <small v-if="story.analysis_summary">{{ story.analysis_summary }}</small>
              </div>
              <small>{{
                statusLabel(documents.get(story.document_id || "")?.status || story.status || "")
              }}</small>
              <a
                v-if="asUrl(story.url)"
                :href="asUrl(story.url)"
                target="_blank"
                rel="noreferrer"
                aria-label="查看原文"
                ><ArrowUpRight :size="16"
              /></a>
            </div>
          </section>
        </div>
        <aside class="stack">
          <section class="panel stack-sm">
            <h2>档案信息</h2>
            <dl>
              <dt>世界</dt>
              <dd>
                <NuxtLink :to="`${base}/overview`">{{ world?.name }}</NuxtLink>
              </dd>
              <template v-if="item.faction_id"
                ><dt>所属势力</dt>
                <dd>
                  <NuxtLink :to="`${base}/lore/${item.faction_id}`">{{ names.get(item.faction_id) }}</NuxtLink>
                </dd></template
              >
              <template v-if="source"
                ><dt>来源</dt>
                <dd>
                  <NuxtLink :to="`${base}/sources/${source.id}`">{{ source.title }}</NuxtLink>
                </dd></template
              >
              <dt>创建</dt>
              <dd>{{ formatDate(item.created_at) }}</dd>
              <dt>更新</dt>
              <dd>{{ formatDate(item.updated_at) }}</dd>
            </dl>
            <div v-if="item.tags.length" class="tags">
              <NuxtLink
                v-for="tag in item.tags"
                :key="tag"
                class="tag"
                :to="{ path: base + '/lore', query: { search: tag } }"
                ># {{ tag }}</NuxtLink
              >
            </div>
            <NuxtLink class="btn" :to="{ path: base + '/nexus', query: { search: item.name } }" no-prefetch
              >在关系图中查看<ArrowUpRight :size="15"
            /></NuxtLink>
          </section>
          <section v-if="companions.length" class="panel">
            <h2 class="panel-title"><Users :size="17" />共同出场</h2>
            <NuxtLink
              v-for="entry in companions"
              :key="entry.id"
              :to="`${base}/lore/${entry.id}`"
              class="data-row"
            >
              <div class="data-copy">
                <strong>{{ entry.name }}</strong><small>{{
                  entry.shared_story_titles?.slice(0, 2).join("、")
                }}</small>
              </div>
              <small>{{ entry.shared_story_count }} 篇</small>
            </NuxtLink>
          </section>
          <section v-if="profile?.date_markers?.length" class="panel">
            <h2 class="panel-title"><Clock3 :size="17" />时间线索</h2>
            <div class="tags">
              <span v-for="value in profile.date_markers" :key="value" class="tag">{{ value }}</span>
            </div>
          </section>
          <p v-if="profile?.source_note" class="muted">{{ profile.source_note }}</p>
        </aside>
      </div>
      <LoreEditor
        v-if="editing"
        :item="item"
        @close="editing = false"
        @saved="saved"
        @deleted="navigateTo(base + '/lore')"
      />
      <RelationEditor
        v-if="adding"
        :item="relation"
        :source-id="id"
        :entities="data.entities"
        @close="adding = false"
        @saved="saved"
      />
    </template>
  </div>
</template>

<style scoped>
.title {
  flex: 1;
  min-width: min(260px, 100%);
}
.title h1 {
  margin-top: 10px;
}
.columns {
  display: grid;
  grid-template-columns: minmax(0, 1.95fr) minmax(270px, 1fr);
  gap: 18px;
  min-width: 0;
}
dl {
  display: grid;
  grid-template-columns: 68px minmax(0, 1fr);
  gap: 12px 14px;
  align-items: baseline;
}
dl + .prose {
  margin-top: 18px;
}
dt {
  color: var(--dim);
  font-size: 13px;
}
dd a,
.direction a,
.small a {
  color: var(--mint);
}
a:hover {
  text-decoration: underline;
}
blockquote {
  border-left: 2px solid var(--mint);
  margin: 10px 0;
  padding: 6px 14px;
  background: var(--field);
}
.data-row {
  padding-inline: 0;
}
.data-copy a,
.direction {
  overflow-wrap: anywhere;
}
.direction {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}
aside .btn {
  margin-top: 10px;
}
@media (max-width: 985px) {
  .columns {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
