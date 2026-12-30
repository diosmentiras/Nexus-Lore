import type { EntityType, RelationType } from "~/utils/lore"

export type ExtractType = Exclude<EntityType, "world">
export interface DraftEntity {
  name: string
  entity_type: ExtractType
  summary?: string
  background?: string
  character?: Partial<Record<keyof typeof characterFields, string>>
  faction?: string
  source_text?: string | null
  tags: string[]
  relations: [string, RelationType, string | null][]
}
export interface DraftEvent {
  title: string
  date: string
  date_context?: string
  description?: string
  entities: string[]
  source_text?: string | null
  tags: string[]
}
export interface Draft {
  entities: DraftEntity[]
  events: DraftEvent[]
  source_document_id?: string
  batch_id?: string
  warnings: string[]
}

// Native EventSource only issues GETs. Use a POST stream to avoid putting
// unpublished prose in URLs or server access logs.
async function* readFrames(body: ReadableStream<Uint8Array>) {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ""
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const blocks = buffer.split(/\r?\n\r?\n/)
      buffer = blocks.pop() || ""
      for (const block of blocks) {
        const lines = block.split(/\r?\n/)
        const type = lines
          .find((line) => line.startsWith("event:"))
          ?.slice(6)
          .trim()
        const json = lines
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart())
          .join("\n")
        if (type && json) yield { type, data: JSON.parse(json) }
      }
    }
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}

export function useExtraction(worldId: string) {
  const state = ref<"idle" | "streaming" | "preview" | "cancelled" | "error">("idle")
  const result = ref<Draft>()
  const output = ref("")
  const progress = ref("")
  const error = ref("")
  let taskId = ""
  let controller: AbortController | undefined
  function cancel() {
    if (state.value !== "streaming") return
    state.value = "cancelled"
    if (taskId) {
      void fetch(`/api/extract/tasks/${taskId}?world_id=${worldId}`, {
        method: "DELETE",
        keepalive: true,
      }).catch(() => {})
    }
    controller?.abort()
    controller = undefined
    taskId = ""
    output.value = ""
  }

  async function start(input: { text: string; types: ExtractType[]; source_document_id?: string }) {
    cancel()
    const abort = new AbortController()
    controller = abort
    state.value = "streaming"
    result.value = undefined
    output.value = ""
    error.value = ""
    progress.value = "正在连接模型…"
    taskId = ""
    try {
      const response = await fetch("/api/extract/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: JSON.stringify({ ...input, world_id: worldId }),
        signal: abort.signal,
      })
      if (!response.ok || !response.body) {
        const data = await response.json().catch(() => null)
        throw new Error(errorText({ data }, "无法启动提取，请测试模型连接。"))
      }
      for await (const frame of readFrames(response.body)) {
        if (abort.signal.aborted) return
        const { type, data } = frame
        if (type === "start") taskId = data.task_id
        if (type === "chunk") progress.value = `正在提取第 ${data.index} / ${data.total} 段`
        if (type === "token") output.value = (output.value + data.text).slice(-6500)
        if (type === "error") throw new Error(data.detail)
        if (type === "cancelled") {
          state.value = "cancelled"
          return
        }
        if (type === "preview") {
          result.value = data
          state.value = "preview"
          return
        }
      }
      throw new Error("提取流意外结束，尚未写入数据。")
    } catch (reason) {
      if (abort.signal.aborted) return
      state.value = "error"
      error.value = reason instanceof Error ? reason.message : "模型服务异常"
    } finally {
      if (controller === abort) {
        controller = undefined
        taskId = ""
      }
    }
  }
  onBeforeUnmount(cancel)
  return { state, result, progress, output, error, start, cancel }
}
