<script setup lang="ts">
import {
  BookOpen,
  Boxes,
  CheckCheck,
  ChevronDown,
  ChevronRight,
  Clock3,
  Database,
  Files,
  Globe2,
  LayoutDashboard,
  Menu,
  Orbit,
  Search,
  Settings2,
  X,
} from "lucide-vue-next"

const route = useRoute()
const { selectedWorldId, selectedWorld, worlds, loadWorlds, failure, selectWorld, restoreSelection } =
  useWorlds()
await loadWorlds()
const section = computed(() => route.path.match(/^\/worlds\/[^/]+\/([^/]+)/)?.[1] || "")
const worldParam = computed(() => (typeof route.params.worldId === "string" ? route.params.worldId : ""))
const inWorld = computed(() => Boolean(worldParam.value))
const ready = ref(false)
const search = ref(false)
const menu = ref(false)
const base = computed(() => `/worlds/${selectedWorldId.value}`)
const nav = [
  { key: "overview", label: "世界总览", icon: LayoutDashboard },
  { key: "sources", label: "来源文章", icon: Files },
  { key: "lore", label: "设定库", icon: BookOpen },
  { key: "chronicle", label: "时间线", icon: Clock3 },
  { key: "nexus", label: "关系图", icon: Orbit },
  { key: "linter", label: "设定检查", icon: CheckCheck },
  { key: "data", label: "导入与导出", icon: Database },
]
const title = computed(
  () =>
    nav.find((item) => item.key === section.value)?.label || (route.path === "/settings" ? "设置" : "世界库"),
)
useHead({
  title: computed(
    () =>
      `${title.value}${inWorld.value && selectedWorld.value ? " · " + selectedWorld.value.name : ""} · Nexus Lore`,
  ),
})

function keydown(event: KeyboardEvent) {
  if (event.key === "Escape") menu.value = false
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k" && selectedWorldId.value) {
    event.preventDefault()
    if (search.value || !document.querySelector("dialog[open]")) search.value = !search.value
    menu.value = false
  }
}
function switchWorld(event: Event) {
  const id = (event.target as HTMLSelectElement).value
  navigateTo(`/worlds/${id}/${section.value || "overview"}`)
}
watch(
  worldParam,
  (id) => {
    if (id) selectWorld(id)
  },
  { immediate: true },
)
watch(
  () => route.fullPath,
  () => {
    menu.value = false
    search.value = false
  },
)
onMounted(() => {
  ready.value = true
  if (inWorld.value) selectWorld(worldParam.value)
  else restoreSelection()
  window.addEventListener("keydown", keydown)
})
onBeforeUnmount(() => window.removeEventListener("keydown", keydown))
</script>

<template>
  <div class="studio" :aria-busy="!ready">
    <a href="#main" class="skip">跳至正文</a>
    <button v-if="menu" class="scrim" aria-label="关闭菜单" @click="menu = false" />
    <aside :class="{ open: menu }" class="sidebar">
      <header class="spread">
        <NuxtLink class="brand" to="/worlds" aria-label="Nexus Lore 世界库" @click="menu = false">
          <img src="/mark.svg" width="36" height="36" alt="" />Nexus<span>Lore</span>
        </NuxtLink>
        <button class="mobile-only icon-btn ghost" aria-label="收起侧栏" @click="menu = false">
          <X :size="18" />
        </button>
      </header>
      <nav aria-label="资料库">
        <NuxtLink to="/worlds" class="nav-link" :class="{ current: !inWorld && route.path !== '/settings' }">
          <Boxes :size="18" />世界库<span class="counter mono">{{ worlds.length }}</span>
        </NuxtLink>
      </nav>
      <div v-if="selectedWorld" class="workspace-links">
        <p class="nav-caption">当前世界</p>
        <label class="world-picker">
          <span class="globe"><Globe2 :size="17" /></span>
          <span class="ellipsis">{{ selectedWorld.name }}</span><ChevronDown :size="16" />
          <select :value="selectedWorldId" aria-label="切换世界" @change="switchWorld">
            <option v-for="world in worlds" :key="world.id" :value="world.id">{{ world.name }}</option>
          </select>
        </label>
        <nav aria-label="世界工作区">
          <NuxtLink
            v-for="link in nav"
            :key="link.key"
            :to="`${base}/${link.key}`"
            class="nav-link"
            :class="{ current: section === link.key }"
            :no-prefetch="link.key === 'nexus'"
            @click="menu = false"
          >
            <component :is="link.icon" :size="18" />{{ link.label }}
          </NuxtLink>
        </nav>
      </div>
      <footer>
        <NuxtLink to="/settings" class="nav-link" :class="{ current: route.path === '/settings' }">
          <Settings2 :size="18" />设置<span class="counter mono">v0.3</span>
        </NuxtLink>
      </footer>
    </aside>
    <div class="body">
      <header class="topbar">
        <button
          class="mobile-only icon-btn ghost"
          aria-label="打开菜单"
          :aria-expanded="menu"
          @click="menu = true"
        >
          <Menu :size="21" />
        </button>
        <nav class="crumbs" aria-label="路径">
          <NuxtLink to="/worlds" class="root-crumb"
            ><img src="/mark.svg" width="27" height="27" alt="世界库" /><span>世界库</span></NuxtLink
          >
          <template v-if="inWorld">
            <ChevronRight :size="14" />
            <NuxtLink :to="`${base}/overview`" class="ellipsis">{{ selectedWorld?.name }}</NuxtLink>
          </template>
          <template v-if="inWorld || title !== '世界库'"
            ><ChevronRight :size="14" /><span>{{ title }}</span></template
          >
        </nav>
        <button class="find" :disabled="!selectedWorldId" aria-label="快速查找" @click="search = true">
          <Search :size="16" /><span>快速查找</span><kbd>Ctrl K</kbd>
        </button>
      </header>
      <main id="main" tabindex="-1">
        <div v-if="failure" role="alert" class="notice error">
          {{ failure }}<button class="btn compact" @click="loadWorlds(true)">重试</button>
        </div>
        <div v-else-if="inWorld && !worlds.some((item) => item.id === worldParam)" class="empty">
          <strong>该世界不存在</strong><NuxtLink class="btn" to="/">返回世界库</NuxtLink>
        </div>
        <slot v-else />
      </main>
    </div>
    <StudioSearch v-if="search" :world-id="selectedWorldId" @close="search = false" />
  </div>
</template>

<style scoped>
.studio {
  --sidebar: 232px;
  --pad: clamp(24px, 3vw, 52px);
  min-height: 100dvh;
}
.skip {
  position: fixed;
  left: 15px;
  top: -100px;
  background: var(--mint);
  color: var(--bg);
  padding: 8px;
  z-index: 60;
}
.skip:focus {
  top: 10px;
}
.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  width: var(--sidebar);
  z-index: 20;
  background: var(--side);
  border-right: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  overflow: auto;
  padding: 0 15px 14px;
}
.sidebar > header {
  min-height: 86px;
  padding: 0 10px;
}
.brand {
  display: flex;
  align-items: center;
  font-weight: 700;
  font-size: 21px;
  letter-spacing: -0.8px;
}
.brand img {
  margin-right: 11px;
}
.brand span {
  font-weight: 500;
  color: var(--mint);
  margin-left: 3px;
}
.sidebar nav {
  display: grid;
  gap: 4px;
}
.nav-link {
  display: flex;
  min-height: 43px;
  align-items: center;
  gap: 13px;
  padding: 0 13px;
  color: var(--muted);
  border-radius: 9px;
  font-weight: 520;
  font-size: 14px;
}
.nav-link:hover {
  background: var(--raised);
  color: var(--ink);
}
.nav-link.current {
  color: var(--mint);
  background: linear-gradient(100deg, #1d393a, #182d32);
  box-shadow: inset 0 0 0 1px #294547;
}
.counter {
  margin-left: auto;
  color: var(--dim);
  font-size: 12px;
}
.current .counter {
  color: inherit;
}
.workspace-links {
  margin: 19px 0;
  padding-top: 20px;
  border-top: 1px solid var(--line);
}
.nav-caption {
  font-weight: 550;
  font-size: 12px;
  color: var(--dim);
  margin: 0 11px 10px;
}
.world-picker {
  position: relative;
  display: grid;
  grid-template-columns: 29px minmax(0, 1fr) 16px;
  align-items: center;
  gap: 10px;
  padding: 10px 11px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--panel);
  margin-bottom: 15px;
  color: var(--ink);
  font-size: 14px;
  font-weight: 600;
}
.world-picker:hover,
.world-picker:focus-within {
  border-color: var(--hover);
}
.globe {
  border-radius: 8px;
  width: 29px;
  height: 29px;
  display: grid;
  place-items: center;
  color: #b6afff;
  background: #2d2a4c;
}
.world-picker > select {
  position: absolute;
  inset: 0;
  padding: 0;
  margin: 0;
  opacity: 0;
  height: 100%;
}
.sidebar footer {
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--line);
}
.body {
  margin-left: var(--sidebar);
  min-width: 0;
}
.topbar {
  position: sticky;
  z-index: 10;
  top: 0;
  border-bottom: 1px solid var(--line);
  background: #0d1119ed;
  backdrop-filter: blur(16px);
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 64px;
  padding: 0 var(--pad);
}
.crumbs,
.root-crumb {
  display: flex;
  align-items: center;
  gap: 11px;
  color: var(--muted);
  min-width: 0;
  white-space: nowrap;
  font-size: 13px;
}
.crumbs > span:last-child {
  color: var(--ink);
}
.crumbs svg {
  color: #64738b;
}
.root-crumb img {
  display: none;
}
.find {
  margin-left: auto;
  padding: 6px 9px 6px 12px;
  display: flex;
  align-items: center;
  gap: 9px;
  background: var(--panel);
  border: 1px solid var(--line);
  color: var(--muted);
  border-radius: 9px;
  font-size: 13px;
  flex-shrink: 0;
}
.find kbd {
  margin-left: 28px;
  line-height: 1.15;
}
.find:hover {
  border-color: var(--hover);
  color: var(--ink);
}
main {
  max-width: 1550px;
  margin: 0 auto;
  padding: 30px var(--pad) 60px;
  outline: none;
}
.mobile-only,
.scrim {
  display: none;
}
@media (max-width: 1100px) {
  .studio {
    --sidebar: 204px;
    --pad: 24px;
  }
  .sidebar {
    padding-inline: 10px;
  }
}
@media (max-width: 850px) {
  .studio {
    --pad: 18px;
  }
  .mobile-only {
    display: inline-flex;
  }
  .body {
    margin-left: 0;
  }
  .sidebar {
    width: min(290px, 85%);
    transform: translateX(-100%);
    visibility: hidden;
  }
  .sidebar.open {
    transform: none;
    visibility: visible;
  }
  .scrim {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 19;
    background: #000a;
    width: 100%;
  }
  .topbar {
    min-height: 56px;
    padding: 0 13px;
    gap: 8px;
  }
  main {
    padding-top: 21px;
  }
  .root-crumb img {
    display: block;
  }
  .find {
    border: 0;
    background: none;
    padding: 10px;
  }
  .find svg {
    width: 20px;
    height: 20px;
  }
  .find kbd,
  .find span,
  .root-crumb span {
    display: none;
  }
  .crumbs {
    gap: 7px;
  }
}
@media (max-width: 450px) {
  .studio {
    --pad: 15px;
  }
}
</style>
