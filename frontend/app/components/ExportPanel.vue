<script setup lang="ts">
import { Archive, Download, Library } from "lucide-vue-next"
import type { World } from "~/utils/lore"
defineProps<{ world: World }>()
</script>

<template>
  <section class="panel stack">
    <div class="export-row">
      <span class="export-icon"><Library :size="21" /></span>
      <div>
        <h3>静态维基</h3>
        <p>
          解压后打开 index.html
          即可离线浏览。包含设定、人物小传、时间线、关系和来源链接，不含来源正文或内部证据。发布前请检查全部页面。
        </p>
      </div>
      <a class="btn" :href="`/api/export/wiki?world_id=${world.id}`" :download="`${world.slug}-wiki.zip`"
        ><Download :size="16" />下载维基 ZIP</a
      >
    </div>
    <hr />
    <div class="export-row">
      <span class="export-icon"><Archive :size="21" /></span>
      <div>
        <h3>JSON 备份</h3>
        <p>含来源全文、设定、关系、时间线和检查结果。请妥善保管，勿将备份当作公开维基发布。</p>
      </div>
      <div class="actions">
        <a class="btn" :href="`/api/export?world_id=${world.id}`" :download="`${world.slug}-backup.json`"
          ><Download :size="16" />当前世界</a
        >
        <a class="btn ghost" href="/api/export" download="nexus-lore-backup.json">全部世界</a>
      </div>
    </div>
  </section>
</template>

<style scoped>
.export-row {
  display: grid;
  grid-template-columns: 42px minmax(0, 1fr) auto;
  align-items: center;
  gap: 17px;
}
.export-icon {
  display: grid;
  place-items: center;
  height: 42px;
  border-radius: 12px;
  color: var(--mint);
  background: var(--mint-soft);
}
.export-row:last-child .export-icon {
  color: var(--lilac);
  background: #2b2844;
}
p {
  font-size: 13px;
  color: var(--muted);
  margin-top: 5px;
  max-width: 70ch;
}
@media (max-width: 930px) {
  .export-row {
    grid-template-columns: 38px 1fr;
  }
  .export-row > :last-child {
    grid-column: 2;
  }
}
@media (max-width: 530px) {
  .export-row {
    gap: 10px;
  }
  .export-row > :last-child {
    grid-column: 1/-1;
    justify-self: start;
  }
}
</style>
