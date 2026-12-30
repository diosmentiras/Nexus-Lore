<script setup lang="ts">
import type { SourceChoice } from "~/utils/lore"
const id = defineModel<string | null>({ required: true })
const { scope } = useWorkspace()
const { data, error } = useFetch<SourceChoice[]>("/api/documents/choices", { query: scope })
</script>
<template>
  <label
    >资料来源
    <select v-model="id" aria-label="资料来源">
      <option :value="null">未关联来源</option>
      <option v-for="doc in data" :key="doc.id" :value="doc.id">
        {{ doc.title }}{{ doc.status === "missing" ? "（待补）" : "" }}
      </option>
    </select>
    <small v-if="error" class="danger">来源列表加载失败</small>
  </label>
</template>
