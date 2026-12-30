<script setup lang="ts">
import {
  Activity,
  ArrowUpRight,
  CheckCircle,
  Cpu,
  Database,
  Globe2,
  Pencil,
  Plus,
  Trash2,
} from "lucide-vue-next"
import type { AiConfig, World } from "~/utils/lore"
interface Status {
  ok: boolean
  model_available?: boolean
  model?: string
  detail?: string
  models?: string[]
}
const { selectedWorld, selectedWorldId, worlds, selectWorld, deleteWorld } = useWorlds()
const { data: config, error, refresh } = await useFetch<AiConfig>("/api/extract/status")
const { problem, busy, run } = useEditor()
const status = ref<Status>()
const editor = ref<"new" | "edit">()
const deleting = ref<World>()
const confirmation = ref("")
const notice = ref("")
function test() {
  status.value = undefined
  run(async () => {
    await refresh()
    status.value = await $fetch<Status>("/api/extract/test", { method: "POST" })
  })
}
function saved(world: World) {
  editor.value = undefined
  notice.value = `已保存「${world.name}」`
}
function remove() {
  run(async () => {
    if (!deleting.value || confirmation.value !== deleting.value.name || deleting.value.slug === "default")
      return
    await deleteWorld(deleting.value.id)
    notice.value = "已删除所选世界"
    deleting.value = undefined
    confirmation.value = ""
  })
}
function selectSettingWorld(event: Event) {
  selectWorld((event.target as HTMLSelectElement).value)
  notice.value = ""
}
function confirmDelete() {
  deleting.value = selectedWorld.value
  problem.value = ""
  confirmation.value = ""
}
</script>

<template>
  <div class="settings">
    <div class="heading">
      <div>
        <h1>设置</h1>
        <p>管理世界、测试模型服务和备份资料</p>
      </div>
    </div>
    <div class="stack">
      <p v-if="notice" class="notice" role="status"><CheckCircle :size="16" />{{ notice }}</p>
      <section class="panel stack">
        <div class="spread">
          <h2 class="row"><Globe2 :size="19" class="accent" />世界管理</h2>
          <button class="btn" @click="editor = 'new'"><Plus :size="15" />新建世界</button>
        </div>
        <div v-if="selectedWorld" class="controls">
          <label
            >当前世界
            <select :value="selectedWorldId" aria-label="设置当前世界" @change="selectSettingWorld">
              <option v-for="item in worlds" :key="item.id" :value="item.id">
                {{ item.name }} · {{ item.slug }}
              </option>
            </select>
          </label>
          <div class="actions">
            <button class="btn" @click="editor = 'edit'"><Pencil :size="15" />编辑</button>
            <NuxtLink :to="`/worlds/${selectedWorldId}/overview`" class="btn primary"
              >进入工作区<ArrowUpRight :size="16"
            /></NuxtLink>
          </div>
        </div>
      </section>
      <section class="panel stack">
        <div class="spread">
          <h2 class="row"><Cpu :size="19" class="accent" />模型服务</h2>
          <button class="btn" :disabled="busy" @click="test">
            <Activity :size="16" />{{ busy && !deleting ? "正在测试…" : "测试连接" }}
          </button>
        </div>
        <dl v-if="config">
          <dt>服务商</dt>
          <dd>{{ config.provider }}</dd>
          <dt>模型</dt>
          <dd>{{ config.model === "auto" ? status?.model || "自动选择唯一的本地模型" : config.model }}</dd>
          <dt>服务地址</dt>
          <dd>{{ config.endpoint }}</dd>
          <dt v-if="config.provider !== 'ollama'">API 密钥</dt>
          <dd v-if="config.provider !== 'ollama'">{{ config.has_api_key ? "已配置" : "未配置" }}</dd>
        </dl>
        <p class="muted">
          在后端的 .env 文件中调整 AI_PROVIDER、AI_ENDPOINT 和 AI_MODEL
          后，重启后端即可生效。使用云端模型时，所选正文会发送到服务商。
        </p>
        <p v-if="error || (problem && !deleting)" class="notice error" role="alert">
          {{ problem || "读取模型配置失败" }}
        </p>
        <div
          v-if="status"
          class="notice"
          :class="{ error: !status.ok, warning: status.ok && !status.model_available }"
          role="status"
        >
          {{ status.ok && status.model_available ? `连接成功，模型 ${status.model} 可用` : status.detail }}
        </div>
        <p v-if="status?.models?.length" class="small">服务返回的模型 · {{ status.models.join("、") }}</p>
      </section>
      <template v-if="selectedWorld">
        <div class="spread">
          <h2 class="row"><Database :size="18" class="accent" />数据管理</h2>
          <NuxtLink class="text-btn" :to="`/worlds/${selectedWorldId}/data`"
            >预览导入和撤销历史<ArrowUpRight :size="15"
          /></NuxtLink>
        </div>
        <ExportPanel :world="selectedWorld" />
        <section class="panel spread">
          <div>
            <h3>删除当前世界</h3>
            <p class="muted">
              {{
                selectedWorld.slug === "default"
                  ? "默认世界不可删除。"
                  : "此操作会永久删除当前世界的全部资料及导入历史。"
              }}
            </p>
          </div>
          <button
            class="btn destructive"
            :disabled="selectedWorld.slug === 'default' || busy"
            @click="confirmDelete"
          >
            <Trash2 :size="16" />删除世界
          </button>
        </section>
      </template>
      <small>Nexus Lore · v0.3.0 · MIT License</small>
    </div>
    <WorldEditor
      v-if="editor"
      :item="editor === 'edit' ? selectedWorld : undefined"
      @close="editor = undefined"
      @saved="saved"
    />
    <StudioDialog v-if="deleting" title="永久删除世界" :busy="busy" @close="deleting = undefined">
      <form class="stack" @submit.prevent="remove">
        <p>此操作无法撤销。请确认已备份「{{ deleting.name }}」的全部资料。</p>
        <label
          >输入世界名称以确认<input
            v-model="confirmation"
            autofocus
            autocomplete="off"
            :placeholder="deleting.name"
        /></label>
        <p v-if="problem" class="notice error" role="alert">{{ problem }}</p>
        <div class="form-end">
          <button type="button" class="btn ghost" @click="deleting = undefined">取消</button>
          <button class="btn destructive" :disabled="busy || confirmation !== deleting.name">永久删除</button>
        </div>
      </form>
    </StudioDialog>
  </div>
</template>
<style scoped>
.settings {
  max-width: 1020px;
}
.controls {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 16px;
  align-items: end;
}
dl {
  display: grid;
  grid-template-columns: 85px minmax(0, 1fr);
  gap: 12px;
}
dt {
  color: var(--dim);
}
dd {
  font-family: var(--mono);
}
.muted {
  font-size: 13px;
  line-height: 1.8;
}
@media (max-width: 720px) {
  .controls {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
