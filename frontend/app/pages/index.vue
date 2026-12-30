<script setup lang="ts">
import {
  ArrowUpRight,
  BookOpen,
  Compass,
  Files,
  Globe2,
  LayoutGrid,
  List,
  Moon,
  Orbit,
  Pin,
  Plus,
  Search,
  Star,
  Sun,
  Telescope,
} from "lucide-vue-next"
import type { Overview, World, WorldSummary } from "~/utils/lore"

definePageMeta({ alias: ["/worlds"] })
const { selectedWorldId, selectWorld } = useWorlds()
const { data, error, refresh } = await useFetch<Overview>("/api/dashboard/overview")
const creating = ref(false)
const search = ref("")
const cards = ref(true)
const order = ref("size")
const pinned = ref<string[]>([])
const icons = [Compass, Orbit, Moon, Sun, Globe2, Star, Telescope]
const list = computed(() => data.value?.world_summaries || [])
const current = computed(() => list.value.find((world) => world.id === selectedWorldId.value) || list.value[0])
const filtered = computed(() => {
  const items = list.value.filter((world) =>
    matches([world.name, world.description, world.slug].join(" "), search.value),
  )
  return items.sort((a, b) => {
    const favorite = Number(pinned.value.includes(b.id)) - Number(pinned.value.includes(a.id))
    if (favorite) return favorite
    if (order.value === "name") return a.name.localeCompare(b.name, "zh-CN")
    if (order.value === "lore") return b.entity_count - a.entity_count
    return b.document_count - a.document_count
  })
})
const pristine = computed(
  () => list.value.length === 1 && !data.value?.lore && !data.value?.documents && !data.value?.events,
)
function symbol(world: WorldSummary) {
  return [...world.id].reduce((value, ch) => (value * 31 + ch.charCodeAt(0)) % 653, 0)
}
function togglePin(id: string) {
  pinned.value = pinned.value.includes(id)
    ? pinned.value.filter((value) => value !== id)
    : [id, ...pinned.value]
  try {
    localStorage.setItem("nexus:pins", JSON.stringify(pinned.value))
  } catch {
    /* Optional preference. */
  }
}
function created(world: World) {
  creating.value = false
  navigateTo(`/worlds/${world.id}/overview`)
}
onMounted(() => {
  try {
    const saved = JSON.parse(localStorage.getItem("nexus:pins") || "[]")
    if (Array.isArray(saved)) pinned.value = saved
  } catch {
    /* Use default order. */
  }
})
</script>

<template>
  <div class="library">
    <div class="heading">
      <div>
        <h1>世界库</h1>
        <p v-if="data">
          {{ num(data.worlds) }} 个世界 · {{ num(data.documents) }} 篇来源 · {{ num(data.lore) }} 项设定 ·
          {{ num(data.events) }} 个事件
        </p>
      </div>
      <button class="btn primary" @click="creating = true"><Plus :size="17" />新建世界</button>
    </div>
    <div v-if="error" class="notice error">
      读取世界库失败<button class="btn compact" @click="refresh()">重试</button>
    </div>
    <WorldBanner v-if="current" :world="current" library>
      <NuxtLink v-if="pristine" class="btn" :to="`/worlds/${current.id}/data?example=1`">预览示例世界</NuxtLink>
    </WorldBanner>
    <section class="directory">
      <header class="spread">
        <h2>
          全部世界 <small class="mono">{{ filtered.length }}</small>
        </h2>
        <div class="tools">
          <label class="search-field"
            ><Search :size="16" />
            <input v-model="search" type="search" placeholder="搜索世界名称或简介" aria-label="搜索世界" />
          </label>
          <select v-model="order" aria-label="世界排序">
            <option value="size">来源最多</option>
            <option value="lore">设定最多</option>
            <option value="name">按名称</option>
          </select>
          <div class="segment">
            <button aria-label="卡片视图" :aria-pressed="cards" @click="cards = true">
              <LayoutGrid :size="16" />
            </button>
            <button aria-label="列表视图" :aria-pressed="!cards" @click="cards = false">
              <List :size="17" />
            </button>
          </div>
        </div>
      </header>
      <div class="directory-grid" :class="{ rows: !cards }">
        <article
          v-for="world in filtered"
          :key="world.id"
          class="world panel"
          :class="{ active: current?.id === world.id }"
        >
          <NuxtLink
            :to="`/worlds/${world.id}/overview`"
            :aria-label="`打开${world.name}`"
            no-prefetch
            class="cover-link"
            @click="selectWorld(world.id)"
          />
          <div class="identity">
            <span class="symbol" :style="{ '--hue': String(160 + (symbol(world) % 215)) }">
              <component :is="icons[symbol(world) % icons.length]" :size="21" />
            </span>
            <h3 class="ellipsis" :title="world.name">{{ world.name }}</h3>
            <button
              class="pin"
              :class="{ fixed: pinned.includes(world.id) }"
              :aria-pressed="pinned.includes(world.id)"
              :title="pinned.includes(world.id) ? '取消置顶' : '置顶世界'"
              :aria-label="`置顶${world.name}`"
              @click="togglePin(world.id)"
            >
              <Pin :size="15" />
            </button>
          </div>
          <p class="clamp">{{ world.description || "尚未添加世界简介" }}</p>
          <footer>
            <span><Files :size="14" />{{ world.document_count }} 篇来源</span>
            <span><BookOpen :size="14" />{{ world.entity_count }} 项设定</span>
            <ArrowUpRight :size="17" />
          </footer>
        </article>
      </div>
      <div v-if="!filtered.length && !error" class="empty">
        <Search :size="28" />没有匹配的世界<button class="text-btn" @click="search = ''">清空搜索</button>
      </div>
    </section>
    <WorldEditor v-if="creating" @close="creating = false" @saved="created" />
  </div>
</template>

<style scoped>
.directory {
  margin-top: 30px;
}
.directory > header {
  margin-bottom: 16px;
}
.directory h2 small {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 6px;
  font-weight: 500;
  background: var(--raised);
  vertical-align: middle;
  margin-left: 6px;
}
.tools {
  width: min(480px, 100%);
  flex-wrap: nowrap;
}
.tools select,
.tools input {
  min-height: 39px;
  padding-block: 7px;
  font-size: 13px;
}
.tools select {
  width: 116px;
}
.segment button {
  padding: 0 10px;
}
.directory-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(300px, 100%), 1fr));
  gap: 15px;
}
.world {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 19px 20px 16px;
  transition:
    border-color 0.18s,
    background-color 0.18s;
}
.cover-link {
  position: absolute;
  inset: 0;
  border-radius: inherit;
}
.world.active {
  border-color: #35574f;
}
.world:hover {
  background: var(--raised);
  border-color: var(--hover);
}
.world:hover footer > svg {
  color: var(--mint);
}
.identity,
.world footer,
.world footer span {
  display: flex;
  align-items: center;
  min-width: 0;
}
.identity {
  gap: 12px;
}
.identity h3 {
  font-size: 16px;
  line-height: 1.7;
}
.symbol {
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  border-radius: 11px;
  background: hsl(var(--hue) 28% 22%);
  box-shadow: inset 0 0 0 1px hsl(var(--hue) 30% 33% / 0.65);
  color: hsl(var(--hue) 75% 76%);
}
.pin {
  position: relative;
  color: var(--dim);
  margin-left: auto;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border-radius: 7px;
}
.pin:hover,
.pin.fixed {
  color: var(--amber);
  background: #f5c58a12;
}
.world p {
  font-size: 13px;
  color: var(--muted);
  margin: 14px 0 19px;
  line-height: 1.75;
  min-height: 3.5em;
}
.world footer {
  gap: 18px;
  font-size: 12px;
  color: var(--dim);
  border-top: 1px solid var(--line);
  padding-top: 14px;
  margin-top: auto;
}
.world footer span {
  gap: 6px;
}
.world footer > svg {
  margin-left: auto;
}
.rows {
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
}
.rows .world {
  display: grid;
  grid-template-columns: minmax(180px, 1fr) minmax(0, 1fr) 240px;
  align-items: center;
  gap: 20px;
  padding: 13px 17px;
}
.rows .world p {
  margin: 0;
  min-height: 0;
  -webkit-line-clamp: 1;
}
.rows .world footer {
  margin: 0;
  padding: 0;
  border: 0;
}
@media (max-width: 1000px) {
  .rows .world {
    grid-template-columns: minmax(0, 1fr) 225px;
  }
  .rows .world p {
    display: none;
  }
}
@media (max-width: 680px) {
  .tools {
    width: 100%;
  }
  .tools > .search-field {
    flex-basis: 150px;
    min-width: 0;
  }
  .tools select {
    flex: 0 0 105px;
  }
  .directory {
    margin-top: 22px;
  }
  .directory-grid {
    grid-template-columns: minmax(0, 1fr);
    gap: 11px;
  }
  .rows .world {
    grid-template-columns: minmax(0, 1fr) 90px;
    gap: 10px;
    padding: 11px;
  }
  .rows .world footer {
    display: grid;
    gap: 2px;
  }
  .rows .world footer > svg {
    display: none;
  }
  .world {
    padding: 16px;
  }
  .world p {
    min-height: unset;
  }
}
@media (max-width: 420px) {
  .directory > header {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
  }
  .directory .tools {
    display: contents;
  }
  .search-field {
    grid-row: 2;
    grid-column: 1/-1;
  }
  .directory .tools select {
    grid-row: 1;
    grid-column: 2;
    justify-self: end;
  }
  .tools .segment {
    display: none;
  }
}
</style>
