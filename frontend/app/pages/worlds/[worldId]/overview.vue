<script setup lang="ts">
import {
  ArrowUpRight,
  BookOpen,
  CheckCheck,
  ChevronRight,
  Clock3,
  Database,
  FileText,
  ListChecks,
  Network,
  Pencil,
  Plus,
  Sparkles,
  Users,
} from "lucide-vue-next"
import type { EntityItem, Overview, ReviewItem } from "~/utils/lore"

const { worldId, world, scope, base } = useWorkspace()
const editing = ref(false)
const { data, error, refresh } = await useAsyncData(`overview-${worldId}`, async () => {
  const [stats, items, review, counts] = await Promise.all([
    $fetch<Overview>("/api/dashboard/overview"),
    $fetch<EntityItem[]>("/api/entities/catalog", { query: scope }),
    $fetch<ReviewItem[]>("/api/events/review", { query: scope }),
    $fetch<{ issues: number; relations: number; implied_memberships: number }>("/api/dashboard", {
      query: scope,
    }),
  ])
  return {
    summary: stats.world_summaries.find((row) => row.id === worldId),
    pending: review.filter((row) => ["pending", "stale"].includes(row.status)).length,
    recent: items.slice(0, 6),
    characters: items.filter((row) => row.entity_type === "character").length,
    ...counts,
  }
})
const summary = computed(() => data.value?.summary)
const points = computed(() => {
  const list = world.value?.meta?.premise_points
  return Array.isArray(list) ? list.filter((item) => typeof item === "string") : []
})
const metrics = computed(() => [
  {
    label: "来源文章",
    icon: FileText,
    count: summary.value?.document_count,
    path: "sources",
    color: "#8cbcff",
  },
  { label: "设定条目", icon: BookOpen, count: summary.value?.entity_count, path: "lore", color: "#79e3ca" },
  { label: "时间事件", icon: Clock3, count: summary.value?.event_count, path: "chronicle", color: "#f5c58a" },
  {
    label: "实体关系",
    icon: Network,
    count: (data.value?.relations ?? 0) + (data.value?.implied_memberships ?? 0),
    path: "nexus",
    color: "#c0afff",
  },
])
const tasks = computed(() => [
  { label: "时间待确认", icon: Clock3, count: data.value?.pending || 0, path: "chronicle?review=1" },
  {
    label: "待补来源",
    icon: FileText,
    count: (summary.value?.document_count || 0) - (summary.value?.available_document_count || 0),
    path: "sources?status=missing",
  },
  { label: "待处理问题", icon: ListChecks, count: data.value?.issues || 0, path: "linter" },
])
const empty = computed(
  () => !summary.value?.document_count && !summary.value?.entity_count && !summary.value?.event_count,
)
function worldSaved() {
  editing.value = false
  refresh()
}
</script>

<template>
  <div v-if="world && summary" class="stack">
    <WorldBanner :world="summary">
      <NuxtLink class="btn primary" :to="`${base}/lore?new=1`"><Plus :size="16" />新建设定</NuxtLink>
      <NuxtLink class="btn" :to="`${base}/lore?extract=1`"><Sparkles :size="16" />AI 提取</NuxtLink>
      <button class="icon-btn" title="编辑世界" aria-label="编辑世界" @click="editing = true">
        <Pencil :size="16" />
      </button>
    </WorldBanner>
    <div class="metrics">
      <NuxtLink v-for="item in metrics" :key="item.path" :to="`${base}/${item.path}`" no-prefetch class="panel">
        <component :is="item.icon" :size="20" :style="{ color: item.color }" />
        <span>{{ item.label }}</span><strong>{{ num(item.count || 0) }}</strong>
      </NuxtLink>
    </div>
    <div class="overview">
      <div class="stack">
        <section class="panel">
          <div class="section-heading">
            <h2>基本设定</h2>
            <button class="text-btn" @click="editing = true"><Pencil :size="14" />编辑纲要</button>
          </div>
          <div v-if="points.length" class="stack-sm">
            <div v-for="(point, i) in points" :key="i" class="point">
              <small class="mono">{{ String(i + 1).padStart(2, "0") }}</small>
              <p class="prose">{{ point }}</p>
            </div>
          </div>
          <p v-else class="muted">写下这个世界的规则、重要地点或核心冲突，作为后续创作的依据。</p>
          <div v-if="summary.dossier_id || asUrl(world.source_url)" class="links actions">
            <NuxtLink v-if="summary.dossier_id" class="btn compact" :to="`${base}/lore/${summary.dossier_id}`"
              ><BookOpen :size="15" />世界总档案</NuxtLink
            >
            <a
              v-if="asUrl(world.source_url)"
              class="btn compact"
              :href="asUrl(world.source_url)"
              target="_blank"
              rel="noreferrer"
              >原始设定中心<ArrowUpRight :size="14"
            /></a>
          </div>
        </section>
        <section class="panel">
          <div class="section-heading">
            <h2>{{ empty ? "开始创作" : "最近更新" }}</h2>
            <NuxtLink :to="`${base}/lore`" class="text-btn">设定库<ChevronRight :size="14" /></NuxtLink>
          </div>
          <NuxtLink
            v-for="item in data?.recent"
            :key="item.id"
            class="data-row"
            :to="`${base}/lore/${item.id}`"
          >
            <span class="pill" :class="item.entity_type">{{ entityLabels[item.entity_type] }}</span>
            <div class="data-copy">
              <strong>{{ item.name }}</strong><small v-if="item.summary">{{ item.summary }}</small>
            </div>
            <ChevronRight :size="16" />
          </NuxtLink>
          <div v-if="!data?.recent.length" class="stack-sm">
            <NuxtLink class="data-row" :to="`${base}/lore?new=1`"
              ><Users :size="18" class="accent" />
              <div class="data-copy">
                <strong>建立第一张人物卡</strong><small>身份、动机、性格与人物弧光</small>
              </div>
              <ChevronRight :size="15"
            /></NuxtLink>
            <NuxtLink class="data-row" :to="`${base}/sources?new=1`"
              ><FileText :size="18" class="accent" />
              <div class="data-copy">
                <strong>录入一篇草稿</strong><small>归档原文，再提取角色和事件</small>
              </div>
              <ChevronRight :size="15"
            /></NuxtLink>
            <NuxtLink class="data-row" :to="`${base}/data?example=1`"
              ><Database :size="18" class="accent" />
              <div class="data-copy">
                <strong>预览示例世界</strong><small>查看「回声群岛」的设定和时间线</small>
              </div>
              <ChevronRight :size="15"
            /></NuxtLink>
          </div>
        </section>
      </div>
      <aside class="stack">
        <section class="panel">
          <h2 class="panel-title"><CheckCheck :size="19" />核对资料</h2>
          <NuxtLink v-for="task in tasks" :key="task.path" class="data-row" :to="`${base}/${task.path}`">
            <component :is="task.icon" :size="16" /><span class="data-copy">{{ task.label }}</span>
            <strong class="mono" :class="task.count ? 'warn' : 'dim'">{{ task.count }}</strong><ChevronRight
              :size="15"
            />
          </NuxtLink>
          <NuxtLink class="text-btn links" :to="`${base}/linter`"
            >打开设定检查<ArrowUpRight :size="15"
          /></NuxtLink>
        </section>
        <section class="panel stack-sm">
          <h2>资料归档</h2>
          <p class="muted">
            已收录 {{ data?.characters }} 位人物，{{ summary.available_document_count }} 篇正文可读。
          </p>
          <NuxtLink class="btn" :to="`${base}/data`"><Database :size="16" />备份与静态维基</NuxtLink>
        </section>
      </aside>
    </div>
    <WorldEditor v-if="editing" :item="world" @close="editing = false" @saved="worldSaved" />
  </div>
  <div v-else-if="error" class="notice error">
    世界资料读取失败<button class="btn compact" @click="refresh()">重试</button>
  </div>
</template>

<style scoped>
.metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}
.metrics a {
  display: grid;
  grid-template-columns: 24px 1fr;
  align-items: center;
  gap: 5px 10px;
  padding: 18px 20px;
}
.metrics a:hover {
  border-color: var(--hover);
  background: var(--raised);
}
.metrics span {
  color: var(--muted);
  font-size: 13px;
}
.metrics strong {
  font-size: 26px;
  grid-column: 2;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}
.overview {
  display: grid;
  grid-template-columns: minmax(0, 1.8fr) minmax(270px, 1fr);
  gap: 18px;
}
.point {
  display: flex;
  align-items: baseline;
  gap: 15px;
}
.point small {
  color: var(--mint);
}
.links {
  margin-top: 18px;
}
.data-row {
  padding-inline: 4px;
}
.data-row > svg:last-child {
  color: var(--dim);
}
@media (max-width: 1000px) {
  .overview {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 680px) {
  .metrics {
    grid-template-columns: 1fr 1fr;
    gap: 9px;
  }
  .metrics a {
    padding: 13px;
    gap: 5px;
  }
  .metrics strong {
    font-size: 22px;
  }
}
</style>
