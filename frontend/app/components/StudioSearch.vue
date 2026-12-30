<script setup lang="ts">
import { ArrowUpRight, BookOpen, Calendar, FileText, Globe2, Search } from "lucide-vue-next"
import type { EntityItem, LoreEvent, SourceChoice } from "~/utils/lore"

const props = defineProps<{ worldId: string }>()
const emit = defineEmits<{ close: [] }>()
const { worlds } = useWorlds()
const query = ref("")
const index = ref(0)
const base = `/worlds/${props.worldId}`
const scope = { world_id: props.worldId }
const { data, status } = useAsyncData(
  `search-${props.worldId}`,
  async () => {
    const [entities, docs, events] = await Promise.all([
      $fetch<EntityItem[]>("/api/entities/catalog", { query: scope }),
      $fetch<SourceChoice[]>("/api/documents/choices", { query: scope }),
      $fetch<LoreEvent[]>("/api/events", { query: scope }),
    ])
    return { entities, docs, events }
  },
  { server: false },
)
const results = computed(() => {
  const term = query.value
  const select = <T,>(rows: T[], label: (entry: T) => string) =>
    rows.filter((row) => matches(label(row), term)).slice(0, term ? 10 : 3)
  return [
    ...select(data.value?.entities || [], (item) => [item.name, ...item.tags, item.summary].join(" ")).map(
      (item) => ({
        title: item.name,
        type: entityLabels[item.entity_type],
        icon: BookOpen,
        path: `${base}/lore/${item.id}`,
      }),
    ),
    ...select(data.value?.docs || [], (item) => item.title).map((item) => ({
      title: item.title,
      type: "来源",
      icon: FileText,
      path: `${base}/sources/${item.id}`,
    })),
    ...select(data.value?.events || [], (item) => item.title + item.date).map((item) => ({
      title: item.title,
      type: "事件",
      icon: Calendar,
      path: `${base}/chronicle?event=${item.id}`,
    })),
    ...select(worlds.value, (item) => item.name).map((item) => ({
      title: item.name,
      type: "世界",
      icon: Globe2,
      path: `/worlds/${item.id}/overview`,
    })),
    ...(term.trim() && term.trim().length <= 120
      ? [
          {
            title: "在来源正文中查找",
            type: "全文",
            icon: Search,
            path: `${base}/sources?q=${encodeURIComponent(term.trim())}`,
          },
        ]
      : []),
  ]
})
watch(query, () => {
  index.value = 0
})
function move(direction: number) {
  index.value = Math.max(0, Math.min(results.value.length - 1, index.value + direction))
  document.getElementById(`jump-${index.value}`)?.scrollIntoView({ block: "nearest" })
}
function go() {
  const choice = results.value[index.value]
  if (choice) {
    emit("close")
    navigateTo(choice.path)
  }
}
</script>

<template>
  <StudioDialog title="快速查找" @close="emit('close')">
    <label class="search-field"
      ><Search :size="17" />
      <input
        v-model="query"
        type="search"
        autofocus
        placeholder="搜索当前世界中的设定、来源、事件或切换世界"
        aria-label="搜索内容"
        @keydown.down.prevent="move(1)"
        @keydown.up.prevent="move(-1)"
        @keydown.enter.prevent="go"
      />
    </label>
    <div class="choices">
      <NuxtLink
        v-for="(option, i) in results"
        :id="`jump-${i}`"
        :key="option.path"
        :to="option.path"
        class="data-row"
        :class="{ selected: i === index }"
        @click="emit('close')"
        @mouseenter="index = i"
      >
        <component :is="option.icon" :size="16" /><span class="data-copy ellipsis">{{ option.title }}</span>
        <small>{{ option.type }}</small><ArrowUpRight :size="14" />
      </NuxtLink>
      <p v-if="status === 'error'" class="notice error">资料索引加载失败</p>
      <p v-else-if="!results.length" class="empty">
        {{ status === "pending" ? "正在读取…" : "没有匹配的结果" }}
      </p>
    </div>
  </StudioDialog>
</template>

<style scoped>
.choices {
  margin-top: 16px;
  max-height: 50dvh;
  overflow: auto;
}
.selected {
  background: var(--mint-soft);
  color: var(--mint);
  border-radius: 7px;
}
</style>
