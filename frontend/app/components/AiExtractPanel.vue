<script setup lang="ts">
import { Check, CircleCheck, LoaderCircle, Sparkles, Square } from "lucide-vue-next"
import type { Draft, ExtractType } from "~/composables/useExtraction"
import type { AiConfig, SourceDoc } from "~/utils/lore"
const props = defineProps<{ source?: SourceDoc }>()
const emit = defineEmits<{ close: [navigating?: boolean]; saved: [] }>()
const { scope, worldId, base, world } = useWorkspace()
const { data: provider } = useFetch<AiConfig>("/api/extract/status")
const { state, result, progress, output, error, start, cancel } = useExtraction(worldId)
const { busy, run, problem } = useEditor()
const title = ref(props.source?.title || "")
const text = ref(props.source?.content || "")
const types = Object.keys(entityLabels).filter((type): type is ExtractType => type !== "world")
const selected = ref<ExtractType[]>([...types])
const included = ref<boolean[]>([])
const events = ref<boolean[]>([])
const saved = ref<Draft>()
const buffer = ref<HTMLElement>()
const count = computed(() => [...included.value, ...events.value].filter(Boolean).length)
const streaming = computed(() => state.value === "streaming")
const request = computed(() => ({
  text: text.value,
  types: selected.value,
  source_document_id: props.source?.id,
}))
watch(
  output,
  () => {
    if (buffer.value) buffer.value.scrollTop = buffer.value.scrollHeight
  },
  { flush: "post" },
)
watch(result, (draft) => {
  included.value = draft?.entities.map(() => true) || []
  events.value = draft?.events.map(() => true) || []
})
watch([text, selected], () => {
  result.value = undefined
  state.value = "idle"
  error.value = ""
  problem.value = ""
})
function close() {
  if (busy.value) return
  cancel()
  emit("close")
}
function commit() {
  run(async () => {
    if (!result.value) return
    saved.value = await $fetch<Draft>("/api/extract/commit", {
      method: "POST",
      body: {
        ...request.value,
        ...scope,
        source_title: title.value.trim() || null,
        result: {
          entities: result.value.entities.filter((_, i) => included.value[i]),
          events: result.value.events.filter((_, i) => events.value[i]),
        },
      },
    })
    emit("saved")
  })
}
</script>

<template>
  <StudioDialog
    title="从草稿提取设定"
    :description="`保存到「${world?.name}」· 确认前不会写入资料库`"
    large
    :busy="busy"
    @close="close"
  >
    <div v-if="saved" class="stack">
      <div class="notice">
        <CircleCheck :size="19" />{{ saved.batch_id ? "已保存" : "已存在相同记录" }} ·
        {{ saved.entities.length }} 项设定，{{ saved.events.length }} 个事件
      </div>
      <p v-for="warning in saved.warnings" :key="warning" class="warn">{{ warning }}</p>
      <div class="actions">
        <NuxtLink :to="`${base}/lore`" class="btn primary" @click="emit('close', true)">查看设定</NuxtLink>
        <NuxtLink v-if="saved.events.length" :to="`${base}/chronicle`" class="btn" @click="emit('close', true)"
          >查看时间线</NuxtLink
        >
        <NuxtLink :to="`${base}/sources/${saved.source_document_id}`" class="btn" @click="emit('close', true)"
          >来源原文</NuxtLink
        >
        <NuxtLink v-if="saved.batch_id" :to="`${base}/data`" class="text-btn" @click="emit('close', true)"
          >查看导入历史</NuxtLink
        >
      </div>
    </div>
    <div v-else class="draft-layout">
      <section class="stack">
        <label
          >来源标题<input
            v-model="title"
            maxlength="255"
            :disabled="!!source || busy || streaming"
            placeholder="可选，未命名草稿"
        /></label>
        <label
          >原始草稿
          <textarea
            v-model="text"
            :readonly="!!source || streaming || busy"
            rows="9"
            maxlength="250000"
            placeholder="粘贴文章、章节或灵感片段…"
          />
          <small>{{ num(text.length) }} / 250,000 字符</small>
        </label>
        <div class="actions">
          <label v-for="type in types" :key="type" class="check">
            <input v-model="selected" type="checkbox" :value="type" :disabled="busy || streaming" />{{
              entityLabels[type]
            }}
          </label>
        </div>
        <p v-if="provider" class="small">
          正文将发送至 {{ provider.provider }}（{{
            provider.model === "auto" ? "自动选择唯一的本地模型" : provider.model
          }}）<br />{{ provider.endpoint }}
        </p>
        <button v-if="streaming" class="btn destructive" @click="cancel"><Square :size="15" />取消提取</button>
        <button
          v-else
          class="btn"
          :class="{ primary: !result }"
          :disabled="busy || !text.trim() || !selected.length || text.length > 250000 || !provider"
          @click="start(request)"
        >
          <Sparkles :size="16" />{{ result ? "重新提取" : "开始提取" }}
        </button>
      </section>
      <section class="preview stack-sm">
        <div class="spread">
          <h3>提取预览</h3>
          <span v-if="result" class="pill good">已选 {{ count }} 项</span>
        </div>
        <div v-if="streaming" class="stack-sm">
          <p class="row accent"><LoaderCircle :size="17" class="spin" />{{ progress }}</p>
          <pre v-if="output" ref="buffer">{{ output }}</pre>
          <p v-else class="muted">正在等待模型输出，首次加载可能需要一些时间。</p>
        </div>
        <p v-else-if="state === 'cancelled'" class="notice" role="status">已取消提取，未保存任何记录。</p>
        <div v-else-if="error" class="stack-sm">
          <p class="notice error" role="alert">{{ error }}</p>
          <NuxtLink class="text-btn" to="/settings">前往模型设置</NuxtLink>
        </div>
        <template v-else-if="result">
          <p v-if="!result.entities.length && !result.events.length" class="muted">
            没有找到符合类型的内容，可调整选择后重试。
          </p>
          <div v-else class="results">
            <label v-for="(entry, i) in result.entities" :key="'entity' + i" class="candidate">
              <input v-model="included[i]" type="checkbox" :disabled="busy" />
              <span
                ><strong>{{ entry.name }}</strong> · {{ entityLabels[entry.entity_type] }}
                <small v-if="entry.summary">{{ entry.summary }}</small>
                <small v-if="entry.background">{{ entry.background }}</small>
                <small v-if="entry.faction">所属势力 · {{ entry.faction }}</small>
                <small v-for="(value, key) in entry.character" :key="key"
                  >{{ characterFields[key] }} · {{ value }}</small
                >
                <small v-if="entry.source_text" class="quote">原文「{{ entry.source_text }}」</small>
                <small v-for="(rel, j) in entry.relations" :key="j"
                  >{{ relationLabels[rel[1]] }} → {{ rel[0] }} {{ rel[2] }}</small
                >
                <small v-if="entry.tags.length">{{ entry.tags.join(" · ") }}</small>
              </span>
            </label>
            <label v-for="(entry, i) in result.events" :key="'event' + i" class="candidate">
              <input v-model="events[i]" type="checkbox" :disabled="busy" />
              <span
                ><strong>{{ entry.title }}</strong> · {{ entry.date }}
                <small>{{ entry.description }}</small><small>{{ entry.entities.join(" · ") }}</small>
                <small v-if="entry.date_context">依据 · {{ entry.date_context }}</small>
                <small v-if="entry.source_text" class="quote">原文「{{ entry.source_text }}」</small>
              </span>
            </label>
          </div>
          <p class="small">将归档草稿，并补全同名同类设定的空白字段，保留已有正文。缺少目标的关联会跳过。</p>
          <p v-if="problem" class="notice error" role="alert">{{ problem }}</p>
          <button class="btn primary" :disabled="busy || !count" @click="commit">
            <Check :size="17" />{{ busy ? "正在保存…" : "确认入库" }}
          </button>
        </template>
        <div v-else class="empty">
          <Sparkles :size="30" /><strong>在这里核对提取的资料</strong>
          <p>选择要保留的设定和事件，关系随对应的设定一起保存。</p>
        </div>
      </section>
    </div>
  </StudioDialog>
</template>

<style scoped>
.draft-layout {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 24px;
}
.preview {
  padding: 18px;
  background: var(--field);
  border: 1px solid var(--line);
  border-radius: 12px;
  align-content: start;
}
pre,
.results {
  max-height: 42dvh;
  overflow: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
}
pre {
  font: 13px/1.75 var(--mono);
  color: var(--muted);
  white-space: pre-wrap;
}
.candidate {
  display: grid;
  grid-template-columns: 20px 1fr;
  align-items: baseline;
  gap: 8px;
  padding: 11px 0;
  border-bottom: 1px solid var(--line);
  cursor: pointer;
  overflow-wrap: anywhere;
}
.candidate .quote {
  color: var(--mint);
  border-left: 1px solid var(--line);
  padding-left: 8px;
}
.candidate strong {
  color: var(--ink);
  font-size: 15px;
}
.candidate small {
  display: block;
  margin-top: 4px;
  color: var(--muted);
}
@media (max-width: 760px) {
  .draft-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  textarea {
    height: 150px;
  }
}
</style>
