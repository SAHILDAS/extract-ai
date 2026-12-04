export type Scalar = string | number | boolean | null
export type Value = Scalar | Value[] | {[key: string]: Value}
export type Method = 'rules' | 'ner' | 'llm' | 'hybrid'
export type Provider = 'mock' | 'ollama'
export type FieldSpec = {
  name: string; label: string; type: string; required: boolean; aliases: string[]; allowed: string[];
  description?: string; pattern?: string | null; minimum?: string | null; maximum?: string | null;
  min_length?: number | null; max_length?: number | null; date_format?: string | null; instructions?: string;
  case?: string | null; example?: string; ner?: string | null;
}
export type Condition = {target: string; field: string; op: string; value: Value}
export type Rule = {kind: string; fields: string[]}
export type Definition = {name: string; fields: FieldSpec[]; conditions: Condition[]; rules: Rule[]}
export type Version = {id: string; version: number; definition: Definition; json_schema: Value}
export type Schema = {id: string; name: string; latest: Version; sample?: string}
export type Doc = {id: string; name: string; text: string; pages: {page: number; start: number; end: number}[];
  metadata: {type: string; characters: number; token_estimate: number; page_count: number; parse_ms: number}}
export type Candidate = {raw: Value; value: Value; method: string; quote: string | null; start: number | null;
  end: number | null; evidence: string; page: number | null; error?: string}
export type ResultField = {raw: Value; value: Value; value_text?: string | null; status: string; method: string | null; evidence: Candidate | null;
  schema_valid: boolean; business_valid: boolean; agreement: boolean; candidates: Candidate[]}
export type Issue = {field: string; layer: string; code: string; message: string; severity: string}
export type Entity = {text: string; label: string; start: number; end: number; sentence: string}
export type Result = {values: Record<string, Value>; record_json?: string; issues: Issue[]; fields: Record<string, ResultField>;
  duration_ms: number; warnings: string[]; entities: Entity[]; raw_model: string | null;
  json_valid: boolean | null; response_valid?: boolean | null; stage_ms: Record<string, number>;
  metrics: {model: string | null; input_tokens: number | null; output_tokens: number | null; estimated_cost: number | null}}
export type Summary = {id: string; method: Method; provider: Provider | null; status: string; review_status: string;
  revision: number; created_at: string; duration_ms: number; document_name: string; parent_id: string | null}
export type Job = Summary & {document: Doc; schema: Version; original: Result; current: Result}
export type Review = {id: string; revision: number; field: string | null; action: string; created_at: string; reason: string;
  reviewer: string; before: ResultField | null; after: ResultField | null}
export type Metric = {precision: number | null; recall: number | null; f1: number | null}
export type EvalResult = {dataset: string; count: number; id: string; method: Method; provider: Provider | null;
  micro: Metric; record_exact_match: number | null; schema_compliance: number | null; source_span_rate: number | null;
  mean_ms: number | null; fields: Record<string, Metric & {exact_match: number | null}>;
  details: {case_id: string; scenario: string; text: string; expected: Value; actual: Value; failure: string[]}[]}

export const METHODS: Record<Method, string> = {rules:'Rule-based', ner:'Named entity recognition', llm:'LLM extraction', hybrid:'Hybrid'}
export const label = (value: string) => value.replaceAll('_', ' ')
export const percent = (value: number | null) => value === null ? '—' : `${(value * 100).toFixed(1)}%`
export const show = (value: Value | undefined): string =>
  value === null || value === undefined ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value)

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/v1${path}`, init)
  if (!response.ok) {
    const failure = await response.json().catch(() => null)
    throw new Error(typeof failure?.detail === 'string' ? failure.detail : `Request failed (${response.status})`)
  }
  if (response.status === 204) return undefined as T
  return response.json()
}

export const post = <T>(path: string, body: unknown, method = 'POST') =>
  api<T>(path, {method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)})

export function evidenceParts(text: string, start: number, end: number) {
  const chars = Array.from(text)
  if (start < 0 || start >= end || end > chars.length) return null
  return [chars.slice(0, start).join(''), chars.slice(start, end).join(''), chars.slice(end).join('')]
}

export async function download(path: string, name: string) {
  const response = await fetch(`/api/v1${path}`)
  if (!response.ok) throw new Error((await response.json()).detail ?? 'Export failed')
  saveBlob(await response.blob(), name)
}

export function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
