<script setup lang="ts">
import { ChevronLeft, ChevronRight, FileText, Plus, Search } from "lucide-vue-next"
import type { CatalogItem, SourceDoc } from "~/utils/lore"
interface Catalog {
  items: CatalogItem[]
  total: number
  status_counts: Record<string, number>
}
const { scope, base } = useWorkspace()
const route = useRoute()
const editor = ref(route.query.new === "1")
const initial = typeof route.query.q === "string" ? route.query.q.slice(0, 120) : ""
const search = ref(initial)
const term = ref(initial)
const searchContent = ref(true)
const status = ref(String(route.query.status || ""))
const page = ref(1)
const pageSize = 24
const query = computed(() => ({
  ...scope,
  page: page.value,
  page_size: pageSize,
  status: status.value || undefined,
  search: term.value || undefined,
  search_content: term.value ? searchContent.value : undefined,
}))
const { data: catalog, error, pending, refresh } = await useFetch<Catalog>("/api/documents/catalog", { query })
const pages = computed(() => Math.ceil((catalog.value?.total || 0) / pageSize))
const counts = computed(() => catalog.value?.status_counts || {})
const all = computed(() => Object.values(counts.value).reduce((a, b) => a + b, 0))
const statuses = computed(() => [
  "",
  "imported",
  "analyzed",
  "missing",
  ...Object.keys(counts.value).filter((key) => !["imported", "analyzed", "missing"].includes(key)),
])
let timeout: ReturnType<typeof setTimeout>
watch(search, (value) => {
  clearTimeout(timeout)
  timeout = setTimeout(() => {
    page.value = 1
    term.value = value.trim()
  }, 230)
})
watch(
  () => route.query.q,
  (value) => {
    if (typeof value === "string") {
      status.value = ""
      searchContent.value = true
      search.value = value.slice(0, 120)
    }
  },
)
watch([status, searchContent], () => {
  page.value = 1
})
onBeforeUnmount(() => clearTimeout(timeout))
function changePage(value: number) {
  page.value = value
  window.scrollTo({ top: 0, behavior: "instant" })
}
function close() {
  editor.value = false
  if (route.query.new) navigateTo(`${base}/sources`, { replace: true })
}
function saved(doc: SourceDoc) {
  editor.value = false
  navigateTo(`${base}/sources/${doc.id}`, { replace: Boolean(route.query.new) })
}
function resetFilters() {
  search.value = ""
  status.value = ""
}
</script>

<template>
  <div>
    <div class="heading">
      <div>
        <h1>来源文章</h1>
        <p>归档草稿与参考资料，按原文追溯设定。</p>
      </div>
      <button class="btn primary" @click="editor = true"><Plus :size="16" />新增来源</button>
    </div>
    <div class="stack">
      <div class="spread">
        <div class="segment">
          <button v-for="key in statuses" :key="key" :aria-pressed="status === key" @click="status = key">
            {{ key ? statusLabel(key) : "全部" }}<span class="mono">{{ key ? counts[key] || 0 : all }}</span>
          </button>
        </div>
        <div class="row search-bar">
          <label class="search-field"
            ><Search :size="17" /><input
              v-model="search"
              type="search"
              maxlength="120"
              :placeholder="searchContent ? '搜索标题和正文' : '搜索文章标题'"
              aria-label="搜索文章"
          /></label>
          <label class="check"><input type="checkbox" v-model="searchContent" />包含正文</label>
        </div>
      </div>
      <small v-if="term" role="status">{{ pending ? "搜索中…" : `找到 ${catalog?.total || 0} 篇来源` }}</small>
      <div v-if="error" class="notice error">
        来源读取失败<button class="btn compact" @click="refresh()">重试</button>
      </div>
      <div v-else-if="pending && !catalog" class="empty">正在读取来源…</div>
      <div v-else-if="catalog?.items.length" class="panel flat">
        <NuxtLink
          v-for="doc in catalog.items"
          :key="doc.id"
          :to="{
            path: `${base}/sources/${doc.id}`,
            query: doc.match_excerpt ? { q: term } : {},
            hash: doc.match_excerpt ? '#passage' : '',
          }"
          class="data-row"
          no-prefetch
        >
          <FileText class="dim file" :size="18" />
          <span class="data-copy">
            <strong>{{ doc.title }}</strong>
            <small v-if="doc.match_excerpt" class="snippet">{{ doc.match_excerpt }}</small>
            <small v-else>{{
              doc.analysis_summary || doc.meta.catalog_section || doc.source_site || "尚未分析"
            }}</small>
          </span>
          <span class="pill" :class="doc.status">{{ statusLabel(doc.status) }}</span>
          <time class="small">{{ formatDate(doc.updated_at) }}</time><ChevronRight class="dim" :size="15" />
        </NuxtLink>
      </div>
      <div v-else class="empty panel">
        <FileText :size="28" />
        <strong>{{ all ? "没有匹配的来源" : "尚未归档文章" }}</strong>
        <button v-if="all" class="text-btn" @click="resetFilters">清空筛选</button>
        <p v-else>可以直接粘贴正文，或从本地 TXT 和 Markdown 文件载入。</p>
      </div>
      <div v-if="pages > 1" class="row pagination">
        <button
          class="icon-btn"
          :disabled="page <= 1 || pending"
          aria-label="上一页"
          @click="changePage(page - 1)"
        >
          <ChevronLeft :size="17" />
        </button>
        <span class="mono">{{ page }} / {{ pages }}</span>
        <button
          class="icon-btn"
          :disabled="page >= pages || pending"
          aria-label="下一页"
          @click="changePage(page + 1)"
        >
          <ChevronRight :size="17" />
        </button>
      </div>
    </div>
    <SourceEditor v-if="editor" @close="close" @saved="saved" />
  </div>
</template>
<style scoped>
.search-bar {
  width: min(100%, 430px);
  flex-wrap: nowrap;
}
.search-bar .search-field {
  min-width: 0;
}
.search-bar .check {
  white-space: nowrap;
}
.data-copy small.snippet {
  white-space: normal;
  overflow-wrap: anywhere;
  line-height: 1.65;
  color: var(--mint);
}
.pagination {
  justify-content: center;
  gap: 16px;
}
.data-row {
  padding: 16px 20px;
  gap: 15px;
}
time {
  text-align: right;
  width: 120px;
}
@media (max-width: 700px) {
  time,
  .file {
    display: none;
  }
  .search-field {
    max-width: 100%;
  }
  .data-row {
    gap: 8px;
    padding: 13px;
  }
  .segment {
    width: 100%;
  }
  .segment button {
    padding: 5px 7px;
  }
}
</style>
