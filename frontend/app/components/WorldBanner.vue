<script setup lang="ts">
import { ArrowUpRight, BookOpen, Clock3, FileText } from "lucide-vue-next"
import type { WorldSummary } from "~/utils/lore"
defineProps<{ world: WorldSummary; library?: boolean }>()
</script>

<template>
  <section class="banner">
    <div class="horizon" aria-hidden="true" />
    <div class="copy">
      <span class="flag"><span />{{ library ? "当前世界" : "世界工作区" }}</span>
      <component :is="library ? 'h2' : 'h1'">{{ world.name }}</component>
      <p class="clamp">{{ world.description || "从一张人物卡或一段故事开始，记录这个世界。" }}</p>
      <div v-if="library" class="figures">
        <span><FileText :size="15" />{{ num(world.document_count) }} 篇来源</span>
        <span><BookOpen :size="15" />{{ num(world.entity_count) }} 项设定</span>
        <span><Clock3 :size="15" />{{ num(world.event_count) }} 个事件</span>
      </div>
      <div class="actions">
        <NuxtLink v-if="library" class="btn primary" :to="`/worlds/${world.id}/overview`"
          >进入工作区<ArrowUpRight :size="17"
        /></NuxtLink>
        <slot />
      </div>
    </div>
  </section>
</template>

<style scoped>
.banner {
  isolation: isolate;
  position: relative;
  overflow: hidden;
  border: 1px solid #35475b;
  border-radius: 18px;
  min-height: 245px;
  display: flex;
  align-items: center;
  background: #11202f;
}
.horizon,
.banner::after {
  position: absolute;
  inset: 0;
  z-index: -1;
}
.horizon {
  background: url("/horizon.svg") center right / cover no-repeat;
}
.banner::after {
  content: "";
  background:
    linear-gradient(90deg, #101e30 0%, #101e30ee 20%, #101e30c9 46%, transparent 74%),
    linear-gradient(0deg, #09122070, transparent 35%);
}
.copy {
  min-width: 0;
  width: min(640px, 59%);
  padding: 30px 34px;
}
.flag {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 12px;
  font-weight: 550;
  letter-spacing: 0.1em;
  color: var(--mint);
}
.flag span {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--mint);
  box-shadow:
    0 0 0 4px #79e3ca15,
    0 0 12px #66ddbb55;
}
h1,
h2 {
  font-size: clamp(27px, 2.6vw, 40px);
  font-weight: 650;
  line-height: 1.3;
  margin: 11px 0 8px;
  letter-spacing: -0.03em;
  color: #f7fbff;
}
p {
  line-height: 1.7;
  color: #bfcedd;
  font-size: 14px;
}
.figures {
  display: flex;
  flex-wrap: wrap;
  gap: 7px 18px;
  margin-top: 16px;
  color: #d7e5f2;
  font-size: 13px;
}
.figures span {
  display: flex;
  gap: 6px;
  align-items: center;
}
.figures svg {
  color: #97afc6;
}
.actions {
  margin-top: 23px;
}
@media (max-width: 1000px) {
  .copy {
    padding: 26px;
  }
}
@media (max-width: 650px) {
  .banner {
    align-items: flex-end;
    min-height: 330px;
  }
  .horizon {
    background-position: 94% top;
    background-size: auto 65%;
  }
  .banner::after {
    background: linear-gradient(0deg, #101c2d 0%, #101c2dfa 38%, #101c2dbb 56%, transparent 83%);
  }
  .copy {
    width: 100%;
    padding: 125px 19px 20px;
  }
  .flag {
    color: #d1fff5;
    text-shadow: 0 1px 5px #000;
  }
  .figures {
    gap: 8px 12px;
    font-size: 12px;
    margin-top: 12px;
  }
  .actions {
    margin-top: 17px;
  }
  h1,
  h2 {
    font-size: 25px;
  }
  p {
    font-size: 13px;
  }
}
</style>
