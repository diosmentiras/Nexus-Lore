<script setup lang="ts">
import { ArrowUpRight, Check, FileJson, History, Import, RotateCcw, Upload, X } from "lucide-vue-next"
import type { World } from "~/utils/lore"

const kinds = {
  worlds: "世界资料",
  documents: "来源",
  entities: "设定",
  relations: "关系",
  events: "事件",
  issues: "检查",
}
const actions = { created: "新增", updated: "更新", skipped: "跳过" }
const strategies = { skip: "跳过重复", merge: "补全空白", overwrite: "覆盖匹配项", ai: "AI 提取" }
type Kind = keyof typeof kinds
type Action = keyof typeof actions
type Counts = Record<Kind, Record<Action, number>>
interface Backup {
  worlds: World[]
  schema_version?: number
  [key: string]: unknown
}
interface Batch {
  id: string
  source_name: string
  strategy: keyof typeof strategies
  counts: Counts
  rolled_back: boolean
  created_at: string
}
interface Preview {
  counts: Counts
  token: string
  examples: { kind: Kind; action: Action; title: string; fields: string[] }[]
  warnings: string[]
  batch_id?: string | null
}
const { world, worldId, base, scope } = useWorkspace()
const { loadWorlds } = useWorlds()
const { busy, problem, run } = useEditor()
const { data: history, refresh, error } = await useFetch<Batch[]>("/api/imports", { query: scope })
const archive = shallowRef<Backup>()
const sourceId = ref("")
const fileName = ref("")
const includeWorld = ref(false)
const strategy = ref<"skip" | "merge" | "overwrite">("skip")
const preview = ref<Preview>()
const notice = ref("")
const rolling = ref<Batch>()
const fileInput = ref<HTMLInputElement>()
const route = useRoute()
const selected = computed(() => archive.value?.worlds.find((w) => w.id === sourceId.value))
const request = computed(() => {
  const backup = archive.value
  if (!backup || !selected.value) return null
  // A full backup may be very large. Only send the selected source world.
  const subset: Backup = { worlds: [selected.value] }
  if (backup.schema_version !== undefined) subset.schema_version = backup.schema_version
  for (const key of Object.keys(kinds)) {
    if (key === "worlds") continue
    const rows = backup[key]
    if (Array.isArray(rows)) subset[key] = rows.filter((row) => row.world_id === sourceId.value)
  }
  return {
    world_id: worldId,
    source_world_id: sourceId.value,
    archive: subset,
    strategy: strategy.value,
    include_world: includeWorld.value,
  }
})
watch(
  [strategy, includeWorld, sourceId],
  () => {
    preview.value = undefined
    problem.value = ""
    notice.value = ""
  },
  { flush: "sync" },
)

function total(counts: Counts, field: Action) {
  return Object.values(counts).reduce((sum, row) => sum + row[field], 0)
}
function clear() {
  archive.value = undefined
  preview.value = undefined
  sourceId.value = ""
  fileName.value = ""
  includeWorld.value = false
  strategy.value = "skip"
  problem.value = ""
  if (fileInput.value) fileInput.value.value = ""
}
async function pick(file?: File) {
  clear()
  notice.value = ""
  await run(async () => {
    if (file && file.size > 160 * 1024 * 1024) {
      problem.value = "备份超过 160 MB，请改用单世界备份。"
      return
    }
    let backup: Backup
    try {
      backup = file
        ? JSON.parse((await file.text()).replace(/^\uFEFF/, ""))
        : await $fetch<Backup>("/examples/echo-isles.json")
      const ids = new Set(backup.worlds.map((item) => item.id))
      if (!ids.size || ids.size !== backup.worlds.length || [...ids].some((id) => !id)) throw new Error()
      for (const [key, rows] of Object.entries(backup)) {
        if (key === "schema_version" || key === "worlds") continue
        if (!Object.hasOwn(kinds, key) || !Array.isArray(rows) || rows.some((row) => !ids.has(row.world_id)))
          throw new Error()
      }
    } catch {
      problem.value = "文件不是有效的 Nexus Lore 备份，请检查 JSON 格式和记录所属世界。"
      return
    }
    fileName.value = file?.name || "原创示例 · 回声群岛"
    archive.value = backup
    sourceId.value = backup.worlds.find((item) => item.id === worldId)?.id || backup.worlds[0]!.id
    if (!file) await inspect()
  })
}
function onPick(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (file) pick(file)
}
async function inspect() {
  notice.value = ""
  preview.value = undefined
  preview.value = await $fetch<Preview>("/api/imports/preview", { method: "POST", body: request.value })
}
function commit() {
  run(async () => {
    if (!preview.value || !request.value) return
    const report = await $fetch<Preview>("/api/imports/commit", {
      method: "POST",
      body: { ...request.value, token: preview.value.token },
    })
    clear()
    notice.value = report.batch_id
      ? `导入完成，新增 ${total(report.counts, "created")} 项，更新 ${total(report.counts, "updated")} 项。`
      : "没有需要写入的变化。"
    await Promise.all([refresh(), loadWorlds(true)])
  })
}
const undoError = ref("")
async function undo() {
  if (!rolling.value) return
  const id = rolling.value.id
  await run(async () => {
    await $fetch(`/api/imports/${id}/rollback`, { method: "POST", query: scope })
    rolling.value = undefined
    preview.value = undefined
    notice.value = "已撤销该批次，原有记录已恢复。"
    await Promise.all([refresh(), loadWorlds(true)])
  })
  if (problem.value) {
    undoError.value = problem.value
    problem.value = ""
  }
}
onMounted(() => {
  if (route.query.example === "1") pick()
})
function confirmUndo(item: Batch) {
  rolling.value = item
  undoError.value = ""
}
</script>

<template>
  <div v-if="world" class="data-page">
    <div class="heading">
      <div>
        <h1>导入与导出</h1>
        <p>当前世界 · {{ world.name }}</p>
      </div>
    </div>
    <div class="stack">
      <ExportPanel :world="world" />
      <section class="panel stack">
        <div class="spread">
          <div>
            <h2 class="row"><Import :size="19" class="accent" />从备份导入</h2>
            <p class="muted">每次选择一个世界，先核对预览，再写入「{{ world.name }}」。</p>
          </div>
          <input
            ref="fileInput"
            type="file"
            accept="application/json,.json"
            hidden
            aria-label="选择备份文件"
            @change="onPick"
          />
          <div class="actions">
            <button class="btn" :disabled="busy" @click="pick()">预览示例</button>
            <button class="btn primary" :disabled="busy" @click="fileInput?.click()">
              <Upload :size="16" />选择 JSON
            </button>
          </div>
        </div>
        <p v-if="notice" class="notice" role="status">
          {{ notice }}
          <NuxtLink class="text-btn" :to="`${base}/overview`">查看世界<ArrowUpRight :size="15" /></NuxtLink>
        </p>
        <template v-if="archive">
          <div class="file-row row">
            <FileJson :size="18" /><span class="ellipsis">{{ fileName }}</span
            ><button class="icon-btn ghost" aria-label="清除文件" :disabled="busy" @click="clear">
              <X :size="15" />
            </button>
          </div>
          <div class="form-grid">
            <label
              >备份中的世界<select v-model="sourceId" :disabled="busy" aria-label="备份中的世界">
                <option v-for="item in archive.worlds" :key="item.id" :value="item.id">
                  {{ item.name }} · {{ item.slug }}
                </option>
              </select></label
            >
            <label
              >合并策略<select v-model="strategy" :disabled="busy" aria-label="合并策略">
                <option value="skip">跳过重复，仅新增</option>
                <option value="merge">补全空白并合并列表</option>
                <option value="overwrite">覆盖匹配项</option>
              </select></label
            >
          </div>
          <label v-if="strategy !== 'skip'" class="check"
            ><input
              v-model="includeWorld"
              :disabled="busy"
              type="checkbox"
            />同时导入世界名称、简介、纲要与来源，保留当前标识</label
          >
          <p v-if="strategy === 'overwrite'" class="notice warning">
            覆盖会替换匹配条目的内容，未匹配的本地记录会保留。
          </p>
          <p v-else class="small">
            优先按 ID 匹配，再按来源链接、同类型名称和事件日期等信息识别重复。切换策略后需重新预览。
          </p>
          <div v-if="preview" class="report stack-sm">
            <div class="spread">
              <h3>变更预览</h3>
              <small>{{ selected?.name }} → {{ world.name }}</small>
            </div>
            <div class="table">
              <div class="line"><span>记录</span><span>新增</span><span>更新</span><span>跳过</span></div>
              <div v-for="(row, kind) in preview.counts" :key="kind" class="line">
                <span>{{ kinds[kind] }}</span><strong class="accent">{{ row.created }}</strong
                ><strong class="warn">{{ row.updated }}</strong
                ><span>{{ row.skipped }}</span>
              </div>
            </div>
            <p v-for="warning in preview.warnings.slice(0, 5)" :key="warning" class="warn">{{ warning }}</p>
            <details v-if="preview.examples.length">
              <summary>查看条目 · 最多 30 项</summary>
              <div v-for="(sample, i) in preview.examples" :key="i" class="data-row">
                <span class="pill">{{ actions[sample.action] }}</span>
                <div class="data-copy">
                  <strong>{{ kinds[sample.kind] }} · {{ sample.title }}</strong>
                  <small v-if="sample.fields.length">{{ sample.fields.join(" / ") }}</small>
                </div>
              </div>
            </details>
          </div>
          <div class="actions">
            <button v-if="preview" class="btn primary" :disabled="busy" @click="commit">
              <Check :size="16" />{{ busy ? "正在写入…" : "确认导入" }}
            </button>
            <button
              class="btn"
              :class="{ primary: !preview }"
              :disabled="busy || !request"
              @click="run(inspect)"
            >
              {{ preview ? "重新预览" : "生成预览" }}
            </button>
          </div>
        </template>
        <p v-if="problem" class="notice error" role="alert">{{ problem }}</p>
      </section>
      <section class="panel">
        <h2 class="panel-title"><History :size="19" />导入历史</h2>
        <p v-if="error" class="notice error">无法读取导入历史</p>
        <p v-else-if="!history?.length" class="muted">确认导入备份或保存 AI 提取结果后，可在这里撤销写入。</p>
        <template v-else>
          <p class="muted">按最近写入的顺序撤销。若已进行其他编辑，系统会阻止回滚以保留后续工作。</p>
          <div v-for="item in history" :key="item.id" class="data-row">
            <div class="data-copy">
              <strong>{{ item.source_name }} · {{ strategies[item.strategy] }}</strong>
              <small
                >{{ formatDate(item.created_at) }} · 新增 {{ total(item.counts, "created") }} · 更新
                {{ total(item.counts, "updated") }}</small
              >
            </div>
            <span v-if="item.rolled_back" class="pill">已撤销</span>
            <button v-else class="btn compact" :disabled="busy" @click="confirmUndo(item)">
              <RotateCcw :size="14" />撤销
            </button>
          </div>
        </template>
      </section>
    </div>
    <StudioDialog v-if="rolling" title="撤销这次导入？" :busy="busy" @close="rolling = undefined">
      <div class="stack">
        <p>
          将移除「{{ rolling.source_name }}」新增的 {{ total(rolling.counts, "created") }} 项，恢复更新前的
          {{ total(rolling.counts, "updated") }} 项。此操作无法直接重做。
        </p>
        <p v-if="undoError" class="notice error" role="alert">{{ undoError }}</p>
        <div class="form-end">
          <button class="btn ghost" :disabled="busy" @click="rolling = undefined">取消</button
          ><button class="btn destructive" :disabled="busy" @click="undo">确认撤销</button>
        </div>
      </div>
    </StudioDialog>
  </div>
</template>

<style scoped>
.data-page {
  max-width: 1120px;
}
h2 + p {
  margin-top: 6px;
  font-size: 13px;
}
.file-row {
  padding: 7px 10px 7px 14px;
  border-radius: 9px;
  background: var(--field);
  color: var(--muted);
}
.file-row button {
  margin-left: auto;
}
.report {
  background: var(--field);
  padding: 15px;
  border-radius: 10px;
}
.line {
  display: grid;
  grid-template-columns: 1.6fr repeat(3, 1fr);
  border-top: 1px solid var(--line);
  padding: 8px 0;
  font-variant-numeric: tabular-nums;
}
.line:first-child {
  color: var(--dim);
  font-size: 13px;
}
.line > *:not(:first-child) {
  text-align: right;
}
summary {
  cursor: pointer;
  color: var(--muted);
}
.notice {
  flex-wrap: wrap;
}
.data-row {
  padding-inline: 0;
}
</style>
