<script setup lang="ts">
import type { EntityItem, Relation, RelationType } from "~/utils/lore"
const props = defineProps<{ item?: Relation; entities: EntityItem[]; sourceId?: string }>()
const emit = defineEmits<{ close: []; saved: [] }>()
const { scope } = useWorkspace()
const { busy, problem, run } = useEditor()
const values = reactive({
  source_id: props.item?.source_id || props.sourceId || "",
  target_id: props.item?.target_id || "",
  relation_type: (props.item?.relation_type || "ally") as RelationType,
  label: props.item?.label || "",
  date_start: props.item?.date_start || "",
  date_end: props.item?.date_end || "",
  source_document_id: props.item?.source_document_id || null,
})

function submit(remove = false) {
  run(async () => {
    const url = props.item ? `/api/relations/${props.item.id}` : "/api/relations"
    if (remove) await $fetch(url, { method: "DELETE", query: scope })
    else
      await $fetch(url, {
        method: props.item ? "PATCH" : "POST",
        body: {
          ...scope,
          ...values,
          label: values.label.trim() || null,
          date_start: values.date_start.trim() || null,
          date_end: values.date_end.trim() || null,
        },
      })
    emit("saved")
  })
}
</script>

<template>
  <StudioDialog :title="item ? '编辑关系' : '新建关系'" :busy="busy" @close="emit('close')">
    <form class="form-grid" @submit.prevent="submit()">
      <label
        >起点<select v-model="values.source_id" required aria-label="关系起点">
          <option disabled value="">选择设定</option>
          <option v-for="entry in entities" :key="entry.id" :value="entry.id">
            {{ entry.name }} · {{ entityLabels[entry.entity_type] }}
          </option>
        </select></label
      >
      <label
        >终点<select v-model="values.target_id" required aria-label="关系终点">
          <option disabled value="">选择设定</option>
          <option
            v-for="entry in entities"
            :key="entry.id"
            :value="entry.id"
            :disabled="entry.id === values.source_id"
          >
            {{ entry.name }} · {{ entityLabels[entry.entity_type] }}
          </option>
        </select></label
      >
      <label
        >关系类型<select v-model="values.relation_type" aria-label="关系类型">
          <option v-for="(label, key) in relationLabels" :key="key" :value="key">{{ label }}</option>
        </select></label
      >
      <label>说明<input v-model="values.label" maxlength="255" placeholder="例如，昔日的搭档" /></label>
      <label>开始时间<input v-model="values.date_start" maxlength="50" placeholder="可选" /></label>
      <label>结束时间<input v-model="values.date_end" maxlength="50" placeholder="可选" /></label>
      <SourcePicker v-model="values.source_document_id" class="wide" />
      <EditorFooter
        :busy="busy"
        :problem="problem"
        label="保存关系"
        :disabled="!values.source_id || !values.target_id || values.source_id === values.target_id"
        :remove-text="item ? '仅删除此关系，保留两端设定。' : undefined"
        @close="emit('close')"
        @remove="submit(true)"
      />
    </form>
  </StudioDialog>
</template>
