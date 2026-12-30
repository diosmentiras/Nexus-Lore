<script setup lang="ts">
import {
  ArrowUpRight,
  Box,
  CalendarDays,
  Castle,
  FileText,
  Globe2,
  MapPin,
  Scan,
  Sparkles,
  UserRound,
} from "lucide-vue-next"
import type { EntityItem } from "~/utils/lore"
defineProps<{ item: EntityItem; path: string; faction?: string }>()
const icons = {
  character: UserRound,
  faction: Castle,
  location: MapPin,
  event: CalendarDays,
  item: Box,
  containment: Scan,
  world: Globe2,
}
</script>

<template>
  <NuxtLink :to="path" no-prefetch class="panel lore-card">
    <div class="row">
      <span class="pill" :class="item.entity_type"
        ><component :is="icons[item.entity_type]" :size="14" />{{ entityLabels[item.entity_type] }}</span
      >
      <span v-if="item.source_document_id" class="dim" title="已关联来源"><FileText :size="14" /></span>
      <span v-if="item.extracted_by_ai" class="accent" title="AI 提取"><Sparkles :size="14" /></span>
      <ArrowUpRight :size="16" class="dim open" />
    </div>
    <h3>{{ item.name }}</h3>
    <p class="muted clamp">{{ item.summary || "尚未填写简介" }}</p>
    <div class="tags">
      <span v-if="faction" class="small ellipsis">隶属 {{ faction }}</span>
      <span v-for="tag in item.tags.slice(0, 3)" :key="tag" class="tag">{{ tag }}</span>
      <small v-if="item.tags.length > 3">+{{ item.tags.length - 3 }}</small>
    </div>
  </NuxtLink>
</template>

<style scoped>
.lore-card {
  display: flex;
  flex-direction: column;
  padding: 19px;
  transition:
    border-color 0.15s,
    background 0.15s;
}
.lore-card:hover {
  border-color: #47736f;
  background: var(--raised);
}
.open {
  margin-left: auto;
}
h3 {
  margin: 14px 0 7px;
  font-size: 18px;
}
p {
  line-height: 1.8;
  font-size: 13px;
}
.tags {
  margin-top: auto;
  padding-top: 14px;
}
</style>
