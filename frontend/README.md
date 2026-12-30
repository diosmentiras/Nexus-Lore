# Nexus-Lore 前端

Nuxt 4 + Vue 3 + TypeScript。开发环境、部署和完整验证命令见[项目说明](../README.md)与[贡献指南](../CONTRIBUTING.md)。

在本目录执行 `npm ci` 后，可使用 `npm run dev` 开发，`npm run typecheck` 检查应用及测试类型，`npm run build` 生成 Node 服务。生产进程入口为 `.output/server/index.mjs`。

## 路由

| 地址 | 用途 |
| --- | --- |
| `/`、`/worlds` | 世界库、统计、搜索、新建、置顶 |
| `/worlds/:worldId/overview` | 当前世界的纲要、规模、最近更新和待办 |
| `/worlds/:worldId/sources` | 来源目录与正文。追加 `/:documentId` 进入详情 |
| `/worlds/:worldId/lore` | 设定卡和草稿提取。追加 `/:id` 进入详情 |
| `/worlds/:worldId/chronicle` | 事件与时间确认。`?review=1` 直达确认队列 |
| `/worlds/:worldId/nexus` | 3D 星图与关系列表 |
| `/worlds/:worldId/linter` | 检查、定位、解决与重开 |
| `/worlds/:worldId/data` | 导入预览、可撤销历史、JSON 和静态维基 |
| `/settings` | 当前世界、模型连接测试与数据管理 |

## 开发约定

- 浏览器和服务端渲染都访问同源 `/api/**`。`nuxt.config.ts` 在构建时读取 `NUXT_API_PROXY`，默认为 `http://127.0.0.1:8000/api/**`。更换代理后需重新构建。
- `useWorlds` 负责全局选择，`useWorkspace` 保存页面挂载时的世界作用域。写入使用该页面的 `scope`，切换世界会重建页面。
- `useExtraction` 处理 POST 流、UTF-8 增量解码、取消与网络错误。只有用户确认才调用入库接口。
- 共享控件和配色位于 `app/assets/studio.css`。图谱组件仅在需要时加载，支持列表回退。交互回归位于 `tests/`。
