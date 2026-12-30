export const entityLabels = {
  character: "人物",
  faction: "势力",
  location: "地点",
  item: "物品",
  event: "事件",
  containment: "异常",
  world: "世界档案",
} as const
export type EntityType = keyof typeof entityLabels

export const characterFields = {
  aliases: "别名",
  role: "身份",
  appearance: "外貌",
  personality: "性格",
  motivation: "动机",
  conflict: "内在冲突",
  abilities: "能力与局限",
  voice: "说话方式",
  arc: "人物弧光",
}
export const relationLabels = {
  ally: "同盟",
  hostile: "敌对",
  neutral: "中立",
  member: "隶属",
  owns: "拥有",
  located_at: "位于",
  other: "关联",
} as const
export type RelationType = keyof typeof relationLabels

export interface World {
  id: string
  name: string
  slug: string
  description?: string | null
  source_url?: string | null
  meta?: Record<string, unknown>
}
export interface WorldSummary extends World {
  document_count: number
  available_document_count: number
  entity_count: number
  event_count: number
  dossier_id: string | null
}
export interface Overview {
  world_summaries: WorldSummary[]
  worlds: number
  documents: number
  available_documents: number
  lore: number
  events: number
  relations: number
  issues: number
}
export interface SourceChoice {
  id: string
  title: string
  status: string
}
export interface CatalogItem extends SourceChoice {
  match_excerpt?: string | null
  url?: string | null
  source_site?: string | null
  analysis_summary?: string | null
  updated_at: string
  meta: { document_kind?: string; date_markers?: string[]; catalog_section?: string }
}
export interface SourceDoc extends CatalogItem {
  world_id: string
  content: string
}
export interface EntityItem {
  id: string
  name: string
  entity_type: EntityType
  faction_id: string | null
  summary: string | null
  source_document_id: string | null
  tags: string[]
  extracted_by_ai: boolean
}
export interface Story {
  title: string
  url?: string | null
  document_id?: string | null
  status?: string
  analysis_summary?: string
}
interface Evidence extends Story {
  matched_alias: string
  excerpt: string
}
interface CoEntity {
  id: string
  name: string
  shared_story_count: number
  shared_story_titles: string[]
}
export interface LoreEntity extends EntityItem {
  world_id: string
  date: string | null
  date_context: string | null
  background: string | null
  source_text: string | null
  updated_at: string
  created_at: string
  meta: {
    character?: Partial<Record<keyof typeof characterFields, string>>
    canonical_name?: string
    canonical_url?: string
    adaptation?: string
    stories?: Story[]
    profile?: { co_entities?: CoEntity[]; date_markers?: string[]; evidence?: Evidence[]; source_note?: string }
  }
}
export interface Relation {
  id: string
  source_id: string
  target_id: string
  relation_type: RelationType
  label: string | null
  date_start: string | null
  date_end: string | null
  source_document_id: string | null
}
export interface LoreEvent {
  id: string
  title: string
  date: string
  date_order: number
  date_context: string | null
  description: string | null
  entity_ids: string[]
  tags: string[]
  source_document_id: string | null
  source_text: string | null
  meta: { time_review?: { original_date: string } }
}
export interface ReviewItem {
  id: string
  title: string
  date: string
  expression: string
  date_context: string | null
  source_document_id: string | null
  anchor_id: string | null
  anchor_title: string | null
  anchor_date: string | null
  suggested_date: string | null
  status: "pending" | "dismissed" | "confirmed" | "stale"
  reason: string
  revision: string
}
export interface AiConfig {
  provider: string
  endpoint: string
  model: string
  has_api_key: boolean
}

export function errorText(err: unknown, fallback = "操作未完成，请稍后重试") {
  const failure = err as { data?: { detail?: unknown }; message?: string; statusCode?: number }
  const detail = failure?.data?.detail
  if (typeof detail === "string") return detail
  if (Array.isArray(detail))
    return detail
      .slice(0, 3)
      .map((item) => `${(item.loc || []).slice(1).join(" / ")} · ${item.msg}`)
      .join("，")
  return failure?.statusCode === 404 ? "当前世界中找不到这条记录" : fallback
}

export function asUrl(value?: string | null) {
  if (typeof value !== "string") return undefined
  try {
    const url = new URL(value)
    if (["http:", "https:"].includes(url.protocol) && !url.username && !url.password) return url.href
  } catch {
    /* Imported links with invalid schemes stay plain text. */
  }
  return undefined
}

export function statusLabel(status: string) {
  return (
    (
      { imported: "已归档", analyzed: "已分析", missing: "待补正文", analyzing: "分析中" } as Record<
        string,
        string
      >
    )[status] || status
  )
}

export function formatDate(value?: string | null) {
  if (!value) return "未记录"
  const date = new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : value + "Z")
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat("zh-CN", { dateStyle: "medium", timeZone: "Asia/Shanghai" }).format(date)
}

export function tagsFrom(value: string) {
  return [
    ...new Set(
      value
        .split(/[,，、\n]/)
        .map((tag) => tag.trim())
        .filter(Boolean),
    ),
  ]
}
export function matches(value: string, term: string) {
  return value.normalize("NFKC").toLowerCase().includes(term.trim().normalize("NFKC").toLowerCase())
}
export function num(value: number) {
  return value.toLocaleString("zh-CN")
}

export function yearOf(value?: string | null) {
  const match = value
    ?.normalize("NFKC")
    .trim()
    .match(
      /^(公元前|前|-)?\s*(\d{1,5})\s*(?:年|[-/.](?=\d)|$)\s*(?:(\d{1,2})(?:月|[-/.](?=\d)|$)\s*(?:(\d{1,2})[日号]?)?)?$/,
    )
  if (!match) return null
  const year = Number(match[2]) * (match[1] ? -1 : 1)
  if (match[3]) {
    const month = Number(match[3])
    if (!month || month > 12) return null
    const end = new Date(0)
    end.setUTCFullYear(year, month, 0)
    if (match[4] && (!Number(match[4]) || Number(match[4]) > end.getUTCDate())) return null
  }
  return year
}
