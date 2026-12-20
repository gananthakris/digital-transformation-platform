export type Persona = { id: string; name: string; title: string; role: string }
export type Config = {
  company: string
  ai_enabled: boolean
  model: string | null
  personas: Persona[]
  can_start: Record<string, string[]>
  groups: Record<string, { sensitivity: string; description: string }>
  database: string
  tools: string[]
}
export type Employee = { id: string; name: string; email: string; title: string; department: string; manager: string; location: string; start_date?: string; end_date?: string }
export type HrEvent = { id: string; kind: string; employee_id: string; effective_date: string; details: Record<string, string>; employee: Employee; run: { run_id: string; status: string } | null }
export type Step = {
  id: number; server: string; tool: string; args: Record<string, string>; reason: string
  risk: 'low' | 'high' | 'critical' | 'blocked'; rule: string; approver: string | null
  status: string; result?: Record<string, unknown>; error?: string | null
  approved_by?: string; rejected_by?: string; decision_note?: string
}
export type Run = {
  run_id: string; kind: string; event_id: string | null; subject: string; subject_name: string | null
  requested_by: string; status: string; waiting_on: string | null; planner: string | null; created_at: string; updated_at: string
}
export type AuditEvent = { id: number; ts: string; run_id: string | null; actor: string; event: string; detail: Record<string, unknown>; prev_hash: string; hash: string }
export type RunDetail = Run & {
  state: { plan?: Step[]; summary?: string; verification?: { check: string; ok: boolean }[]; planner_notes?: string; note?: string; context?: { employee: Employee } }
  pending: { type: 'approval' | 'failure'; step: Step } | null
  can_act?: boolean; why_not?: string
  audit: AuditEvent[]
}
export type Systems = {
  directory: { email: string; name: string; department: string; status: string; groups: string[]; licenses: string[] }[] | { error: string }
  itsm: { id: string; summary: string; requested_for: string; status: string; created_at: string }[] | { error: string }
  assets: { id: string; employee_id: string; model: string; status: string }[] | { error: string }
  outages: Record<string, boolean>
}

let currentPersona = localStorage.getItem('persona') || 'riley'
export const setApiPersona = (p: string) => { currentPersona = p }

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { ...init, headers: { 'Content-Type': 'application/json', 'X-Persona': currentPersona } })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${res.status})`)
  }
  return res.json()
}
const post = <T,>(path: string, body: unknown = {}) => request<T>(path, { method: 'POST', body: JSON.stringify(body) })

export const api = {
  config: () => request<Config>('/api/config'),
  events: () => request<HrEvent[]>('/api/events'),
  employees: () => request<Employee[]>('/api/employees'),
  runs: () => request<Run[]>('/api/runs'),
  run: (id: string) => request<RunDetail>(`/api/runs/${id}`),
  start: (body: Record<string, string>) => post<Run>('/api/runs', body),
  decide: (id: string, approve: boolean, note: string) => post<Run>(`/api/runs/${id}/decision`, { approve, note }),
  retry: (id: string) => post<Run>(`/api/runs/${id}/retry`),
  abandon: (id: string) => post<Run>(`/api/runs/${id}/abandon`),
  approvals: () => request<(Run & { step: Step })[]>('/api/approvals'),
  audit: () => request<AuditEvent[]>('/api/audit'),
  verify: () => request<{ intact: boolean; events: number; broken_at: number | null }>('/api/audit/verify'),
  systems: () => request<Systems>('/api/systems'),
  outage: (system: string, down: boolean) => post(`/api/systems/${system}/outage`, { down }),
  reset: () => post('/api/demo/reset'),
}
