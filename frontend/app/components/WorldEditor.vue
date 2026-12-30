<script setup lang="ts">
import { Check } from "lucide-vue-next"
import type { World } from "~/utils/lore"

const props = defineProps<{ item?: World }>()
const emit = defineEmits<{ saved: [world: World]; close: [] }>()
const { busy, problem, run } = useEditor()
const { saveWorld } = useWorlds()
const name = ref(props.item?.name || "")
const slug = ref(props.item?.slug || "")
const description = ref(props.item?.description || "")
const sourceUrl = ref(props.item?.source_url || "")
const initial = props.item?.meta?.premise_points
const premise = ref(Array.isArray(initial) ? initial.join("\n") : "")

function submit() {
  run(async () => {
    const handle = name.value
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "")
      .slice(0, 100)
    const saved = await saveWorld(
      {
        name: name.value.trim(),
        slug: slug.value.trim() || `${handle || "world"}-${Math.random().toString(36).slice(2, 10)}`,
        description: description.value.trim() || null,
        source_url: sourceUrl.value.trim() || null,
        meta: {
          ...props.item?.meta,
          premise_points: premise.value
            .split("\n")
            .map((line) => line.trim())
            .filter(Boolean),
        },
      },
      props.item?.id,
    )
    emit("saved", saved)
  })
}
</script>

<template>
  <StudioDialog :title="item ? '编辑世界' : '新建世界'" :busy="busy" @close="emit('close')">
    <form class="stack" @submit.prevent="submit">
      <label
        >世界名称<input v-model="name" autofocus required maxlength="255" placeholder="例如，回声群岛"
      /></label>
      <label
        >简介<textarea v-model="description" rows="3" placeholder="故事发生在哪里，有什么独特的规则？" />
      </label>
      <label
        >基本设定<textarea v-model="premise" rows="3" placeholder="每行一条，写下这个世界的规则或冲突" />
      </label>
      <div class="form-grid">
        <label
          >世界标识<input
            v-model="slug"
            maxlength="120"
            :disabled="item?.slug === 'default'"
            pattern="[a-z0-9][a-z0-9\-]*"
            placeholder="留空自动生成"
        /></label>
        <label>来源链接<input v-model="sourceUrl" type="url" placeholder="https://…" /></label>
      </div>
      <div class="form-end">
        <p v-if="problem" role="alert" class="notice error">{{ problem }}</p>
        <button type="button" class="btn ghost" :disabled="busy" @click="emit('close')">取消</button>
        <button type="submit" class="btn primary" :disabled="busy || !name.trim()">
          <Check :size="16" />{{ item ? "保存更改" : "创建世界" }}
        </button>
      </div>
    </form>
  </StudioDialog>
</template>
