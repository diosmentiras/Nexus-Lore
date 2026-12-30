<script setup lang="ts">
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Expand,
  Layers3,
  List,
  Network,
  Orbit,
  Pencil,
  Plus,
  RefreshCcw,
  Search,
  Waypoints,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-vue-next"
import type { EntityItem, EntityType, Relation, RelationType } from "~/utils/lore"
type NodeType = EntityType | "source"
type LinkType = RelationType | "appears_in"
interface GraphNode {
  id: string
  name: string
  entity_type: NodeType
  color?: string
  canonical_name?: string
  tags: string[]
  status?: string
  summary?: string
}
interface GraphLink {
  relation_id?: string | null
  source: string
  target: string
  relation_type: LinkType
  label?: string
  date_start?: string
  date_end?: string
}
const nodeLabels = { ...entityLabels, source: "来源文章" }
const linkLabels = { ...relationLabels, appears_in: "出现于" }
const modes = [
  { value: "all", label: "全部网络", icon: Layers3 },
  { value: "relations", label: "实体关系", icon: Waypoints },
  { value: "stories", label: "故事脉络", icon: BookOpen },
]
const route = useRoute()
const { scope, base } = useWorkspace()
const { data, refresh, error, pending } = await useAsyncData(`network-${scope.world_id}`, async () => {
  const [graph, entities, relations] = await Promise.all([
    $fetch<{ nodes: GraphNode[]; links: GraphLink[] }>("/api/relations/graph", {
      query: { ...scope, include_documents: true },
    }),
    $fetch<EntityItem[]>("/api/entities/catalog", { query: scope }),
    $fetch<Relation[]>("/api/relations", { query: scope }),
  ])
  return { ...graph, entities, relations }
})
const mode = ref("all")
const view = ref<"graph" | "list">("graph")
const unsupported = ref(false)
const search = ref(String(route.query.search || ""))
const nodeType = ref("")
const edgeType = ref("")
const year = ref<number | string>("")
const selected = ref<GraphNode>()
const editor = ref(false)
const relation = ref<Relation>()
const limit = ref(60)
const graph = ref<{ zoomIn: () => void; zoomOut: () => void; resetView: () => void; reheat: () => void }>()
const nodes = computed(() => data.value?.nodes || [])
const byId = computed(() => new Map(nodes.value.map((node) => [node.id, node])))
const legend = computed(() => [...new Map(nodes.value.map((node) => [node.entity_type, node.color])).entries()])
const availableLinks = computed(() =>
  Object.entries(linkLabels).filter(
    ([type]) => mode.value === "all" || (mode.value === "stories") === (type === "appears_in"),
  ),
)
const filtered = computed(() => {
  const focus = new Set(
    nodes.value
      .filter((node) => {
        if (mode.value === "relations" && node.entity_type === "source") return false
        if (nodeType.value && node.entity_type !== nodeType.value) return false
        return matches([node.name, node.canonical_name, ...(node.tags || [])].join(" "), search.value)
      })
      .map((node) => node.id),
  )
  const restrict = !!(search.value.trim() || nodeType.value)
  const links = (data.value?.links || []).filter((link) => {
    const story = link.relation_type === "appears_in"
    if ((mode.value === "stories" && !story) || (mode.value === "relations" && story)) return false
    if (edgeType.value && edgeType.value !== link.relation_type) return false
    if (year.value !== "") {
      const from = yearOf(link.date_start)
      const to = yearOf(link.date_end)
      if ((from !== null && from > Number(year.value)) || (to !== null && to < Number(year.value))) return false
    }
    return !restrict || focus.has(link.source) || focus.has(link.target)
  })
  const ids = new Set(links.flatMap((link) => [link.source, link.target]))
  if (!edgeType.value && mode.value !== "stories" && year.value === "") focus.forEach((id) => ids.add(id))
  return { nodes: nodes.value.filter((node) => ids.has(node.id)), links }
})
const neighbors = computed(() =>
  filtered.value.links.filter(
    (edge) => edge.source === selected.value?.id || edge.target === selected.value?.id,
  ),
)
function path(id: string) {
  return `${base}/${byId.value.get(id)?.entity_type === "source" ? "sources" : "lore"}/${id}`
}
function edit(link?: GraphLink) {
  relation.value = link ? record(link) : undefined
  editor.value = true
}
const relationsById = computed(() => new Map(data.value?.relations.map((row) => [row.id, row])))
function record(link: GraphLink) {
  return link.relation_id ? relationsById.value.get(link.relation_id) : undefined
}
function select(node: { id: string } | null) {
  selected.value = node ? byId.value.get(node.id) : undefined
}
function unavailable() {
  unsupported.value = true
  view.value = "list"
}
watch(mode, () => {
  edgeType.value = ""
  nodeType.value = ""
})
watch([mode, search, nodeType, edgeType, year, view], () => {
  selected.value = undefined
  limit.value = 60
})
watch(
  () => route.query.search,
  (value) => {
    search.value = String(value || "")
  },
)
function resetFilters() {
  mode.value = "all"
  search.value = ""
  nodeType.value = ""
  edgeType.value = ""
  year.value = ""
}
function relationSaved() {
  editor.value = false
  refresh()
}
</script>

<template>
  <div>
    <header class="heading">
      <div>
        <h1>关系图</h1>
        <p>{{ filtered.nodes.length }} 个节点 · {{ filtered.links.length }} 条连接</p>
      </div>
      <div class="actions">
        <div class="segment">
          <button :aria-pressed="view === 'graph'" :disabled="unsupported" @click="view = 'graph'">
            <Orbit :size="15" />星图
          </button>
          <button :aria-pressed="view === 'list'" @click="view = 'list'"><List :size="15" />列表</button>
        </div>
        <button class="btn primary" :disabled="!data || data.entities.length < 2" @click="edit()">
          <Plus :size="16" />新建关系
        </button>
      </div>
    </header>
    <div class="stack-sm">
      <div class="spread">
        <nav class="segment" aria-label="图谱模式">
          <button
            v-for="tab in modes"
            :key="tab.value"
            :aria-pressed="mode === tab.value"
            @click="mode = tab.value"
          >
            <component :is="tab.icon" :size="15" />{{ tab.label }}
          </button>
        </nav>
        <small v-if="year !== ''">未标时间的关系仍会显示</small>
      </div>
      <div class="tools">
        <label class="search-field"
          ><Search :size="16" /><input
            v-model="search"
            type="search"
            aria-label="搜索节点"
            placeholder="名称、原型或标签"
        /></label>
        <select v-model="nodeType" aria-label="节点类型">
          <option value="">全部类型</option>
          <option
            v-for="[type] in legend"
            :key="type"
            :value="type"
            :disabled="mode === 'relations' && type === 'source'"
          >
            {{ nodeLabels[type] }}
          </option>
        </select>
        <select v-model="edgeType" aria-label="筛选关系">
          <option value="">全部关系</option>
          <option v-for="[type, label] in availableLinks" :key="type" :value="type">{{ label }}</option>
        </select>
        <input v-model="year" class="year" type="number" aria-label="关系年份" placeholder="年份" />
      </div>
      <p v-if="unsupported" class="notice info">当前设备未启用 WebGL，已切换到关系列表。</p>
      <div v-if="error" class="notice error">
        图谱加载失败<button class="btn" @click="refresh()">重试</button>
      </div>
      <div v-else-if="!filtered.nodes.length" class="empty panel">
        <Network :size="34" /><strong>{{ pending ? "正在载入…" : "没有可显示的节点" }}</strong>
        <NuxtLink v-if="!nodes.length" :to="`${base}/lore`" class="text-btn">前往设定库添加人物或地点</NuxtLink>
        <button v-else class="text-btn" @click="resetFilters">清除筛选</button>
      </div>
      <div v-else-if="view === 'graph'" class="canvas panel flat">
        <div class="graph-tools">
          <div class="legend">
            <span v-for="[type, color] in legend" :key="type"
              ><i :style="{ background: color }" />{{ nodeLabels[type] }}</span
            >
          </div>
          <div class="row controls">
            <button class="icon-btn ghost" aria-label="放大" @click="graph?.zoomIn()">
              <ZoomIn :size="16" />
            </button>
            <button class="icon-btn ghost" aria-label="缩小" @click="graph?.zoomOut()">
              <ZoomOut :size="16" />
            </button>
            <button class="icon-btn ghost" aria-label="复位视角" @click="graph?.resetView()">
              <Expand :size="16" />
            </button>
            <button class="icon-btn ghost" aria-label="重排" @click="graph?.reheat()">
              <RefreshCcw :size="16" />
            </button>
          </div>
        </div>
        <div class="sphere">
          <LazyEntityRelationGraph
            ref="graph"
            :nodes="filtered.nodes"
            :links="filtered.links"
            :selected-id="selected?.id"
            @node-select="select"
            @unavailable="unavailable"
          />
          <small class="hint">拖动旋转 · 滚动缩放 · 点击节点查看档案</small>
          <aside v-if="selected" class="panel stack-sm">
            <div class="spread">
              <span class="pill">{{ nodeLabels[selected.entity_type] }}</span>
              <button class="icon-btn ghost" aria-label="关闭详情" @click="selected = undefined">
                <X :size="16" />
              </button>
            </div>
            <h2>{{ selected.name }}</h2>
            <p v-if="selected.canonical_name" class="accent">{{ selected.canonical_name }}</p>
            <p class="muted">{{ selected.summary }}</p>
            <div class="tags">
              <span v-for="tag in selected.tags" :key="tag" class="tag">{{ tag }}</span>
            </div>
            <small>{{ neighbors.length }} 条可见连接</small>
            <NuxtLink class="btn" :to="path(selected.id)"
              >查看{{ selected.entity_type === "source" ? "来源文章" : "设定详情" }}<ArrowUpRight :size="16"
            /></NuxtLink>
          </aside>
        </div>
      </div>
      <section v-else class="panel flat">
        <div
          v-for="(link, i) in filtered.links.slice(0, limit)"
          :key="link.relation_id || i"
          class="edge data-row"
        >
          <NuxtLink :to="path(link.source)" no-prefetch>{{ byId.get(link.source)?.name }}</NuxtLink>
          <span class="caption"
            ><span class="pill">{{ linkLabels[link.relation_type] }} <ArrowRight :size="13" /></span>
            <small v-if="link.label">{{ link.label }}</small>
            <small v-if="link.date_start || link.date_end"
              >{{ link.date_start || "…" }} – {{ link.date_end || "…" }}</small
            >
          </span>
          <NuxtLink :to="path(link.target)" no-prefetch>{{ byId.get(link.target)?.name }}</NuxtLink>
          <button v-if="record(link)" class="icon-btn ghost" aria-label="编辑关系" @click="edit(link)">
            <Pencil :size="15" />
          </button>
        </div>
        <div v-if="!filtered.links.length" class="empty">暂无可见关系，可选择两个设定建立连接。</div>
        <button v-if="filtered.links.length > limit" class="btn more" @click="limit += 60">查看更多</button>
      </section>
      <RelationEditor
        v-if="editor && data"
        :item="relation"
        :entities="data.entities"
        :source-id="selected?.entity_type !== 'source' ? selected?.id : undefined"
        @close="editor = false"
        @saved="relationSaved"
      />
    </div>
  </div>
</template>
<style scoped>
.year {
  width: 110px;
}
.tools select {
  min-width: 118px;
}
.graph-tools,
.legend,
.legend span {
  display: flex;
  gap: 12px;
  align-items: center;
}
.graph-tools {
  padding: 5px 10px 5px 16px;
  justify-content: space-between;
  border-bottom: 1px solid var(--line);
}
.legend {
  flex-wrap: wrap;
  gap: 5px 13px;
}
.legend span {
  font-size: 12px;
  gap: 5px;
  color: var(--muted);
}
.legend i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}
.controls {
  gap: 0;
}
.controls button {
  width: 32px;
}
.sphere {
  height: clamp(490px, 63vh, 920px);
  position: relative;
}
.hint {
  position: absolute;
  bottom: 14px;
  left: 16px;
  pointer-events: none;
}
aside {
  z-index: 4;
  position: absolute;
  top: 15px;
  right: 15px;
  width: min(310px, calc(100% - 30px));
  max-height: calc(100% - 30px);
  overflow: auto;
  background: #161d2bec;
  backdrop-filter: blur(12px);
}
.edge {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(105px, 1fr) minmax(0, 1fr) 36px;
  overflow-wrap: anywhere;
}
.caption {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
}
.more {
  display: flex;
  margin: 16px auto;
}
@media (max-width: 700px) {
  .sphere {
    height: clamp(370px, 51dvh, 480px);
  }
  .graph-tools {
    flex-wrap: wrap;
    gap: 4px;
  }
  .tools select {
    min-width: 0;
    flex: 1;
    padding-inline: 5px;
  }
  .year {
    width: 80px;
  }
  .edge {
    grid-template-columns: 1fr 85px 1fr 25px;
    gap: 6px;
    font-size: 13px;
  }
  .edge .icon-btn {
    width: 25px;
  }
  .segment button {
    padding-inline: 8px;
  }
}
</style>
