<script setup lang="ts">
import { UserRound } from "lucide-vue-next"
import type { EntityItem, EntityType, LoreEntity } from "~/utils/lore"

const props = defineProps<{ item?: LoreEntity; sourceId?: string; initialType?: EntityType }>()
const emit = defineEmits<{ close: []; saved: [entity: LoreEntity]; deleted: [] }>()
const { scope } = useWorkspace()
const { busy, problem, run } = useEditor()
const { data: entities } = useFetch<EntityItem[]>("/api/entities/catalog", { query: scope })
const factions = computed(() =>
  entities.value?.filter((item) => item.entity_type === "faction" && item.id !== props.item?.id),
)
const draft = reactive({
  name: props.item?.name || "",
  entity_type: props.item?.entity_type || props.initialType || "character",
  faction_id: props.item?.faction_id || null,
  summary: props.item?.summary || "",
  background: props.item?.background || "",
  tags: props.item?.tags.join("，") || "",
  date: props.item?.date || "",
  date_context: props.item?.date_context || "",
  source_document_id: props.item?.source_document_id || props.sourceId || null,
  source_text: props.item?.source_text || "",
})
const character = reactive({ ...props.item?.meta?.character })
const hasSource = Boolean(props.item?.date || props.item?.date_context || props.item?.source_text)
function submit() {
  run(async () => {
    const meta = { ...props.item?.meta }
    if (draft.entity_type === "character") {
      meta.character = Object.fromEntries(
        Object.entries(character).filter(([, value]) => typeof value !== "string" || value.trim()),
      )
    }
    const record = await $fetch<LoreEntity>(props.item ? `/api/entities/${props.item.id}` : "/api/entities", {
      method: props.item ? "PATCH" : "POST",
      body: {
        ...draft,
        ...scope,
        meta,
        tags: tagsFrom(draft.tags),
        date: draft.date.trim() || null,
        date_context: draft.date_context.trim() || null,
        source_text: draft.source_text.trim() || null,
        summary: draft.summary.trim() || null,
        background: draft.background.trim() || null,
      },
    })
    emit("saved", record)
  })
}
function remove() {
  run(async () => {
    await $fetch(`/api/entities/${props.item?.id}`, { method: "DELETE", query: scope })
    emit("deleted")
  })
}
</script>

<template>
  <StudioDialog :title="item ? '编辑设定' : '新建设定'" :busy="busy" large @close="emit('close')">
    <form class="stack" @submit.prevent="submit">
      <div class="form-grid">
        <label
          >名称<input v-model="draft.name" required autofocus maxlength="255" placeholder="设定名称"
        /></label>
        <label
          >类型<select v-model="draft.entity_type" aria-label="设定类型">
            <option v-for="(name, key) in entityLabels" :key="key" :value="key">{{ name }}</option>
          </select></label
        >
        <label
          >所属势力<select v-model="draft.faction_id" aria-label="所属势力">
            <option :value="null">无所属势力</option>
            <option v-for="faction in factions" :key="faction.id" :value="faction.id">
              {{ faction.name }}
            </option>
          </select></label
        >
        <label>标签<input v-model="draft.tags" placeholder="用逗号分隔，如领航员，旧港" /></label>
        <label class="wide"
          >一句话简介<input v-model="draft.summary" placeholder="概括这个设定在故事中的作用"
        /></label>
      </div>
      <section v-if="draft.entity_type === 'character'" class="profile">
        <h3 class="row"><UserRound :size="17" class="accent" />人物小传<small>可选</small></h3>
        <div class="form-grid">
          <label v-for="(field, key) in characterFields" :key="key" :class="{ wide: key === 'arc' }"
            >{{ field }}
            <textarea
              v-if="key === 'arc'"
              v-model="character[key]"
              rows="2"
              placeholder="故事开始时，他或她相信什么？结局时又改变了什么？"
            />
            <input v-else v-model="character[key]" :placeholder="field" />
          </label>
        </div>
      </section>
      <label
        >背景与经历<textarea
          v-model="draft.background"
          rows="4"
          placeholder="详细设定、经历、规则或其他补充…"
        />
      </label>
      <SourcePicker v-model="draft.source_document_id" />
      <details :open="hasSource">
        <summary>时间与原文依据</summary>
        <div class="form-grid">
          <label>时间<input v-model="draft.date" maxlength="50" placeholder="例如，第三纪元" /></label>
          <label>时间依据<input v-model="draft.date_context" placeholder="时间线索来自哪里？" /></label>
          <label class="wide">原文摘录<textarea v-model="draft.source_text" rows="2" /></label>
        </div>
      </details>
      <EditorFooter
        :busy="busy"
        :problem="problem"
        :disabled="!draft.name.trim()"
        label="保存设定"
        :remove-text="
          item ? '将删除该设定及关联关系，并从事件和势力归属中移除引用。来源和事件本身会保留。' : undefined
        "
        @close="emit('close')"
        @remove="remove"
      />
    </form>
  </StudioDialog>
</template>

<style scoped>
.profile {
  background: var(--field);
  padding: 18px;
  border-radius: 12px;
}
.profile :deep(input),
.profile textarea {
  background: var(--panel) !important;
}
.profile h3 {
  margin-bottom: 13px;
}
.profile .form-grid {
  gap: 12px 16px;
}
summary {
  cursor: pointer;
  color: var(--muted);
}
details > div {
  margin-top: 14px;
}
</style>
