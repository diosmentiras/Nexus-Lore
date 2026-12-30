<script setup lang="ts">
import type { EntityItem, LoreEvent } from "~/utils/lore"
const props = defineProps<{ item?: LoreEvent; entities: EntityItem[]; entityId?: string; sourceId?: string }>()
const emit = defineEmits<{ close: []; saved: [id?: string] }>()
const { scope } = useWorkspace()
const { busy, problem, run } = useEditor()
const query = ref("")
const draft = reactive({
  title: props.item?.title || "",
  date: props.item?.date || "",
  date_context: props.item?.date_context || "",
  description: props.item?.description || "",
  tags: props.item?.tags.join("，") || "",
  entity_ids: props.item ? [...props.item.entity_ids] : props.entityId ? [props.entityId] : [],
  source_document_id: props.item?.source_document_id || props.sourceId || null,
  source_text: props.item?.source_text || "",
})
const entries = computed(() => props.entities.filter((item) => matches(item.name, query.value)))
function submit(remove = false) {
  run(async () => {
    if (remove) {
      await $fetch(`/api/events/${props.item?.id}`, { method: "DELETE", query: scope })
      emit("saved")
      return
    }
    const event = await $fetch<LoreEvent>(props.item ? `/api/events/${props.item.id}` : "/api/events", {
      method: props.item ? "PATCH" : "POST",
      body: {
        ...scope,
        ...draft,
        tags: tagsFrom(draft.tags),
        date_context: draft.date_context.trim() || null,
        description: draft.description.trim() || null,
        source_text: draft.source_text.trim() || null,
      },
    })
    emit("saved", event.id)
  })
}
</script>

<template>
  <StudioDialog :title="item ? '编辑事件' : '新建事件'" :busy="busy" large @close="emit('close')">
    <form class="form-grid" @submit.prevent="submit()">
      <label
        >事件名称<input v-model="draft.title" required maxlength="255" autofocus placeholder="例如，灯塔点亮"
      /></label>
      <label
        >时间<input v-model="draft.date" required maxlength="50" placeholder="1888-04-16、三年后或未知"
      /></label>
      <label class="wide"
        >时间依据<input
          v-model="draft.date_context"
          placeholder="相对时间请注明锚点事件名，例如「林清加入白帆会」之后"
      /></label>
      <p v-if="item?.meta.time_review && draft.date !== item.date" class="notice warning wide">
        手动更改时间会清除原有的时间确认记录。
      </p>
      <label
        >事件描述<textarea v-model="draft.description" rows="6" placeholder="谁在什么地方做了什么？" />
      </label>
      <div class="participants">
        <div class="spread">
          <label for="people">参与设定 · {{ draft.entity_ids.length }} 项</label>
          <button v-if="draft.entity_ids.length" type="button" class="text-btn" @click="draft.entity_ids = []">
            清空
          </button>
        </div>
        <input id="people" v-model="query" type="search" placeholder="筛选人物、地点或物品" />
        <div class="options">
          <label v-for="entry in entries" :key="entry.id" class="check">
            <input v-model="draft.entity_ids" type="checkbox" :value="entry.id" />
            <span class="ellipsis">{{ entry.name }}</span><small>{{ entityLabels[entry.entity_type] }}</small>
          </label>
          <p v-if="!entries.length" class="small">没有可选择的设定</p>
        </div>
      </div>
      <SourcePicker v-model="draft.source_document_id" />
      <label>标签<input v-model="draft.tags" placeholder="用逗号分隔" /></label>
      <label class="wide">原文摘录<textarea v-model="draft.source_text" rows="2" /></label>
      <EditorFooter
        :problem="problem"
        :busy="busy"
        label="保存事件"
        :disabled="!draft.title.trim() || !draft.date.trim()"
        :remove-text="item ? '将从时间线删除本事件。关联的设定和原文会保留。' : undefined"
        @close="emit('close')"
        @remove="submit(true)"
      />
    </form>
  </StudioDialog>
</template>
<style scoped>
.participants input[type="search"] {
  width: 100%;
  margin: 6px 0;
  min-height: 34px;
  padding: 6px 9px;
}
.options {
  display: grid;
  gap: 2px;
  max-height: 130px;
  overflow: auto;
  padding: 3px;
}
.check {
  min-height: 28px;
  color: var(--ink);
}
.check small {
  margin-left: auto;
  flex-shrink: 0;
}
</style>
