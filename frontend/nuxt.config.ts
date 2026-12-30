export default defineNuxtConfig({
  compatibilityDate: "2025-07-15",
  devtools: { enabled: false },
  css: ["~/assets/studio.css"],
  vite: {
    // 首次打开关系图时再预构建依赖，会让页面正在加载的模块地址失效。
    optimizeDeps: { include: ["lucide-vue-next", "three", "3d-force-graph"] },
  },
  routeRules: {
    "/api/**": { proxy: process.env.NUXT_API_PROXY || "http://127.0.0.1:8000/api/**" },
  },
  app: {
    head: {
      title: "Nexus Lore · 世界库",
      htmlAttrs: { lang: "zh-CN" },
      meta: [
        { name: "description", content: "Nexus Lore 自托管世界观工作台。整理人物、故事来源、时间与关系。" },
        { name: "theme-color", content: "#0b1017" },
      ],
      link: [{ rel: "icon", type: "image/svg+xml", href: "/mark.svg" }],
    },
  },
})
