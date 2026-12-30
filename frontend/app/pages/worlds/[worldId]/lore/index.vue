<script setup lang="ts">
import { BookOpen, Plus, Search, Sparkles } from "lucide-vue-next"
import type { EntityItem, EntityType, LoreEntity } from "~/utils/lore"
const route = useRoute()
const { base, scope } = useWorkspace()
const search = ref(String(route.query.search || ""))
const type = ref((route.query.type || "") as EntityType | "")
const editor = ref(route.query.new === "1")
const extract = ref(route.query.extract === "1")
const source = ref(typeof route.query.source === "string" ? route.query.source : undefined)
const {
  data: items,
  pending,
  error,
  refresh,
} = await useFetch<EntityItem[]>("/api/entities/catalog", { query: scope })
const types = computed(() =>
  Object.entries(entityLabels).map(([key, label]) => ({
    key,
    label,
    count: items.value?.filter((row) => row.entity_type === key).length || 0,
  })),
)
const byId = computed(() => new Map(items.value?.map((item) => [item.id, item.name])))
const limit = ref(36)
const filtered = computed(() =>
  (items.value || []).filter((item) => {
    if (type.value && item.entity_type !== type.value) return false
    return matches(
      [item.name, item.summary, ...item.tags, byId.value.get(item.faction_id || "")].join(" "),
      search.value,
    )
  }),
)
watch([search, type], () => {
  limit.value = 36
})
watch(
  () => route.query,
  (query) => {
    if (query.new) editor.value = true
    if (query.extract) extract.value = true
    if (typeof query.search === "string") search.value = query.search
  },
)
function close(navigating = false) {
  editor.value = false
  extract.value = false
  if (!navigating && (route.query.new || route.query.extract)) navigateTo(`${base}/lore`, { replace: true })
}
function saved(item: LoreEntity) {
  editor.value = false
  navigateTo(`${base}/lore/${item.id}`, { replace: !!route.query.new })
}
function resetFilters() {
  search.value = ""
  type.value = ""
}
</script>

<template>
  <div>
    <div class="heading">
      <div>
        <h1>设定库</h1>
        <p>共 {{ items?.length || 0 }} 项设定 · {{ types[0]?.count }} 位人物</p>
      </div>
      <div class="actions">
        <button class="btn" @click="extract = true"><Sparkles :size="16" class="accent" />AI 提取</button>
        <button class="btn primary" @click="editor = true"><Plus :size="16" />新建设定</button>
      </div>
    </div>
    <div class="tools">
      <label class="search-field"
        ><Search :size="16" /><input
          v-model="search"
          type="search"
          placeholder="搜索名称、简介、标签或所属势力"
          aria-label="搜索设定"
      /></label>
      <select v-model="type" aria-label="筛选设定类型">
        <option value="">全部类型</option>
        <option v-for="entry in types" :key="entry.key" :value="entry.key">
          {{ entry.label }} · {{ entry.count }}
        </option>
      </select>
    </div>
    <div v-if="error" class="notice error">
      设定加载失败<button class="btn compact" @click="refresh()">重试</button>
    </div>
    <div v-else-if="pending" class="empty">正在读取设定…</div>
    <template v-else-if="filtered.length">
      <div class="lore-grid">
        <LoreCard
          v-for="item in filtered.slice(0, limit)"
          :key="item.id"
          :item="item"
          :path="`${base}/lore/${item.id}`"
          :faction="byId.get(item.faction_id || '')"
        />
      </div>
      <div class="more">
        <button v-if="filtered.length > limit" class="btn" @click="limit += 36">
          查看更多 · 剩余 {{ filtered.length - limit }} 项
        </button>
        <small v-else>共 {{ filtered.length }} 项</small>
      </div>
    </template>
    <div v-else class="empty panel">
      <BookOpen :size="35" />
      <strong>{{ items?.length ? "没有匹配的设定" : "在这里建立第一张设定卡" }}</strong>
      <button v-if="items?.length" class="text-btn" @click="resetFilters">清空筛选</button>
      <template v-else
        ><p>可以手动创作，也可以从草稿中提取人物、事件和关系。</p>
        <button class="btn" @click="editor = true">创建人物卡</button>
      </template>
    </div>
    <LoreEditor
      v-if="editor"
      :source-id="source"
      :initial-type="type || 'character'"
      @close="close"
      @saved="saved"
    />
    <AiExtractPanel v-if="extract" @close="close" @saved="refresh()" />
  </div>
</template>

<style scoped>
.tools {
  margin-bottom: 20px;
}
.tools select {
  width: 170px;
}
.lore-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(275px, 100%), 1fr));
  gap: 15px;
}
.more {
  text-align: center;
  margin-top: 24px;
}
</style>
