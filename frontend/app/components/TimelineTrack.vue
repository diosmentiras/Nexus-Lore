<script setup lang="ts">
import { CalendarRange, Minus, Plus, RotateCcw } from "lucide-vue-next"
import type { LoreEvent } from "~/utils/lore"
const props = defineProps<{ events: LoreEvent[] }>()
const lower = defineModel<number | string>("lower", { required: true })
const upper = defineModel<number | string>("upper", { required: true })
const years = computed(() =>
  props.events.map((row) => yearOf(row.date)).filter((year): year is number => year !== null),
)
const first = computed(() => Math.min(...years.value))
const last = computed(() => Math.max(...years.value))
const start = computed(() => (lower.value === "" ? first.value : Number(lower.value)))
const end = computed(() => (upper.value === "" ? last.value : Number(upper.value)))
const bins = computed(() => {
  if (!years.value.length || start.value > end.value) return []
  const size = Math.max(1, Math.ceil((end.value - start.value + 1) / 42))
  const groups = Array.from({ length: Math.ceil((end.value - start.value + 1) / size) }, (_, i) => ({
    from: start.value + i * size,
    to: Math.min(end.value, start.value + (i + 1) * size - 1),
    count: 0,
  }))
  for (const year of years.value) {
    const group = groups[Math.floor((year - start.value) / size)]
    if (group && year <= end.value) group.count++
  }
  return groups
})
const max = computed(() => Math.max(1, ...bins.value.map((group) => group.count)))
function change(a: number, b: number) {
  lower.value = a
  upper.value = b
}
function reset() {
  lower.value = ""
  upper.value = ""
}
function zoom(scale: number) {
  const midpoint = (start.value + end.value) / 2
  const span = Math.max(1, Math.round((end.value - start.value + 1) * scale))
  if (span >= last.value - first.value + 1) {
    reset()
    return
  }
  const a = Math.max(first.value, Math.min(last.value - span + 1, Math.ceil(midpoint - span / 2)))
  change(a, a + span - 1)
}
</script>

<template>
  <section v-if="years.length" class="track panel stack-sm">
    <div class="spread">
      <div class="row">
        <CalendarRange class="accent" :size="17" /><strong>事件分布</strong><small>点击柱形查看区间</small>
      </div>
      <div class="row controls">
        <input v-model="lower" type="number" step="1" :placeholder="String(first)" aria-label="起始年" /><small
          >至</small
        >
        <input v-model="upper" type="number" step="1" :placeholder="String(last)" aria-label="结束年" />
        <button class="icon-btn ghost" aria-label="缩小时间轴" @click="zoom(2)"><Minus :size="15" /></button>
        <button class="icon-btn ghost" aria-label="放大时间轴" :disabled="end <= start" @click="zoom(0.5)">
          <Plus :size="15" />
        </button>
        <button class="icon-btn ghost" aria-label="重置时间范围" @click="reset">
          <RotateCcw :size="15" />
        </button>
      </div>
    </div>
    <p v-if="start > end" class="warn">起始年不能晚于结束年。</p>
    <template v-else>
      <div class="bars">
        <button
          v-for="bin in bins"
          :key="bin.from"
          :disabled="!bin.count"
          :title="`${bin.from}–${bin.to} 年 · ${bin.count} 个事件`"
          :aria-label="`${bin.from} 至 ${bin.to} 年，${bin.count} 个事件`"
          @click="change(bin.from, bin.to)"
        >
          <span :style="{ height: bin.count ? Math.sqrt(bin.count / max) * 100 + '%' : '3px' }" />
        </button>
      </div>
      <div class="spread mono small">
        <span>{{ start }} 年</span><span v-if="start !== end">{{ end }} 年</span>
      </div>
    </template>
  </section>
</template>
<style scoped>
.track {
  padding: 12px 18px;
}
.controls {
  gap: 4px;
  flex-wrap: wrap;
}
.controls input[type="number"] {
  width: 90px;
  min-height: 33px;
  padding: 5px 8px;
  font: 13px var(--mono);
}
.controls button {
  width: 31px;
  min-height: 31px;
}
.bars {
  display: flex;
  gap: 3px;
  align-items: stretch;
  height: 44px;
  background: repeating-linear-gradient(0deg, var(--line) 0 1px, transparent 1px 19px);
}
.bars button {
  flex: 1;
  display: flex;
  align-items: end;
  justify-content: center;
}
.bars span {
  width: 100%;
  max-width: 72px;
  border-radius: 4px 4px 0 0;
  background: linear-gradient(180deg, #77e2c8, #357169);
}
.bars button:hover:not(:disabled) span {
  background: var(--amber);
}
.bars button:disabled span {
  background: var(--hover);
}
@media (max-width: 490px) {
  .track {
    padding: 12px;
  }
  .controls input[type="number"] {
    width: 75px;
  }
}
</style>
