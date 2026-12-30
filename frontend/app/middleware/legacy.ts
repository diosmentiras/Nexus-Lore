// Keep bookmarks from the single-world UI, but resolve scope before rendering.
export default defineNuxtRouteMiddleware(async (to) => {
  const { loadWorlds, selectedWorldId, restoreSelection } = useWorlds()
  await loadWorlds()
  if (import.meta.client) restoreSelection()
  let id = typeof to.query.world_id === "string" ? to.query.world_id : selectedWorldId.value
  if (typeof to.params.id === "string" && !to.query.world_id) {
    const record = await $fetch<{ world_id: string }>(
      `/api/entities/${encodeURIComponent(to.params.id)}`,
    ).catch(() => null)
    id = record?.world_id || id
  }
  return navigateTo(id ? { path: `/worlds/${encodeURIComponent(id)}${to.path}`, query: to.query } : "/worlds", {
    replace: true,
  })
})
