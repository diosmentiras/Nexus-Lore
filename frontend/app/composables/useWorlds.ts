import type { World } from "~/utils/lore"

const STORAGE_KEY = "nexus-lore:selected-world"

export function useWorlds() {
  const worlds = useState<World[]>("worlds", () => [])
  const selectedWorldId = useState("selectedWorldId", () => "")
  const selectedWorld = computed(() => worlds.value.find((item) => item.id === selectedWorldId.value))
  const failure = useState("worldError", () => "")

  function selectWorld(id: string) {
    if (!worlds.value.some((item) => item.id === id)) return
    selectedWorldId.value = id
    if (import.meta.client) {
      try {
        localStorage.setItem(STORAGE_KEY, id)
      } catch {
        /* Storage may be disabled. */
      }
    }
  }

  function restoreSelection() {
    if (!import.meta.client) return
    try {
      selectWorld(localStorage.getItem(STORAGE_KEY) || "")
    } catch {
      /* In-memory selection still works. */
    }
  }

  async function loadWorlds(force = false) {
    if (!force && worlds.value.length) return
    try {
      const result = await $fetch<World[]>("/api/worlds")
      worlds.value = result
      if (!selectedWorld.value)
        selectedWorldId.value = result.find((item) => item.slug !== "default")?.id || result[0]?.id || ""
      failure.value = ""
    } catch {
      failure.value = "无法连接后端，检查服务后可重试"
    }
  }

  async function saveWorld(body: Partial<World>, id?: string) {
    const saved = await $fetch<World>(id ? `/api/worlds/${id}` : "/api/worlds", {
      method: id ? "PATCH" : "POST",
      body,
    })
    worlds.value = [saved, ...worlds.value.filter((item) => item.id !== saved.id)]
    selectWorld(saved.id)
    return saved
  }

  async function deleteWorld(id: string) {
    await $fetch(`/api/worlds/${id}`, { method: "DELETE" })
    worlds.value = worlds.value.filter((item) => item.id !== id)
    if (worlds.value.length && selectedWorldId.value === id) selectWorld(worlds.value[0]!.id)
  }

  return {
    worlds,
    selectedWorldId,
    selectedWorld,
    failure,
    selectWorld,
    restoreSelection,
    loadWorlds,
    saveWorld,
    deleteWorld,
  }
}

// Each workspace page is keyed by route path. Freeze its scope so late responses
// from an old page cannot write to the newly selected world.
export function useWorkspace() {
  const { worlds } = useWorlds()
  const worldId = String(useRoute().params.worldId)
  const world = computed(() => worlds.value.find((item) => item.id === worldId))
  return { worldId, world, base: `/worlds/${worldId}`, scope: { world_id: worldId } }
}

export function useEditor() {
  const busy = ref(false)
  const problem = ref("")
  async function run(action: () => Promise<void>) {
    if (busy.value) return
    busy.value = true
    problem.value = ""
    try {
      await action()
    } catch (err) {
      problem.value = errorText(err)
    } finally {
      busy.value = false
    }
  }
  return { busy, problem, run }
}
