<script setup lang="ts">
import { FileUp } from "lucide-vue-next"
import type { SourceDoc } from "~/utils/lore"

const props = defineProps<{ item?: SourceDoc }>()
const emit = defineEmits<{ saved: [doc: SourceDoc]; deleted: []; close: [] }>()
const { scope } = useWorkspace()
const { busy, problem, run } = useEditor()
const fileInput = ref<HTMLInputElement>()
const draft = reactive({
  title: props.item?.title || "",
  content: props.item?.status === "missing" ? "" : props.item?.content || "",
  url: props.item?.url || "",
  source_site: props.item?.source_site || "",
})
function pick(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  run(async () => {
    if (file.size > 12 * 1024 * 1024) {
      problem.value = "单篇文件请控制在 12 MB 以内。"
      return
    }
    const content = await file.text()
    if (content.includes("\u0000") || content.includes("\ufffd")) {
      problem.value = "请使用 UTF-8 编码的纯文本或 Markdown 文件。"
      return
    }
    draft.content = content
    if (!draft.title) draft.title = file.name.replace(/\.(txt|md|markdown)$/i, "").slice(0, 255)
  })
}
function submit() {
  run(async () => {
    const values = {
      ...draft,
      title: draft.title.trim(),
      url: draft.url.trim() || null,
      source_site: draft.source_site.trim() || null,
    }
    const result = props.item
      ? await $fetch<SourceDoc>(`/api/documents/${props.item.id}`, {
          method: "PATCH",
          query: scope,
          body: values,
        })
      : await $fetch<SourceDoc>("/api/documents", { method: "POST", body: { ...values, ...scope } })
    emit("saved", result)
  })
}
function remove() {
  run(async () => {
    await $fetch(`/api/documents/${props.item?.id}`, { method: "DELETE", query: scope })
    emit("deleted")
  })
}
</script>

<template>
  <StudioDialog
    :title="!item ? '新增来源' : item.status === 'missing' ? '补充正文' : '编辑来源'"
    :busy="busy"
    large
    @close="emit('close')"
  >
    <form class="stack" @submit.prevent="submit">
      <label
        >标题<input v-model="draft.title" required autofocus maxlength="255" placeholder="章节、资料或故事标题"
      /></label>
      <div class="form-grid">
        <label
          >来源站点<input v-model="draft.source_site" maxlength="120" placeholder="例如，个人手稿"
        /></label>
        <label>原文链接<input v-model="draft.url" type="url" placeholder="https://…" /></label>
      </div>
      <div class="stack-sm">
        <div class="spread">
          <label for="content-body">正文 · {{ num(draft.content.length) }} 字符</label>
          <input
            ref="fileInput"
            type="file"
            accept=".txt,.md,.markdown,text/plain,text/markdown"
            hidden
            aria-label="载入文本文件"
            @change="pick"
          />
          <button type="button" class="text-btn" @click="fileInput?.click()">
            <FileUp :size="16" />载入 TXT / Markdown
          </button>
        </div>
        <textarea
          id="content-body"
          v-model="draft.content"
          rows="11"
          required
          placeholder="在这里写作或粘贴正文…"
        />
        <small v-if="item?.status === 'analyzed' && draft.content !== item.content" class="warn"
          >修改正文后会清除旧分析摘要，已经保存的设定和事件仍保留。</small
        >
      </div>
      <EditorFooter
        :problem="problem"
        :busy="busy"
        :disabled="!draft.content.trim() || !draft.title.trim()"
        label="保存来源"
        :remove-text="item ? '将删除这篇来源正文，保留相关设定和事件。此操作无法撤销。' : undefined"
        @close="emit('close')"
        @remove="remove"
      />
    </form>
  </StudioDialog>
</template>
