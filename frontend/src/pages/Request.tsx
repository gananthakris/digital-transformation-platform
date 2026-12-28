import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, type Employee } from '../api'
import { useSession } from '../session'
import { ErrorNote, PageHeader } from '../ui'

const APPROVER: Record<string, string> = { critical: 'Security must approve.', high: 'The IT manager or Security must approve.' }

export default function Request() {
  const { config, me } = useSession()
  const nav = useNavigate()
  const [employees, setEmployees] = useState<Employee[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [described, setDescribed] = useState(false) // describe it in words instead of picking a group
  const [form, setForm] = useState({ employee_id: '', group: '', justification: '', note: '' })

  useEffect(() => {
    api.employees().then(setEmployees).catch((e) => setError(e.message))
  }, [])

  const kind = described ? 'custom' : 'access'
  const allowed = !me || !!config?.can_start[kind]?.includes(me.role)
  const who = config?.personas.filter((p) => config.can_start[kind]?.includes(p.role)).map((p) => p.name).join(' or ')
  const group = config?.groups[form.group]
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const { employee_id, group, justification, note } = form
      const run = await api.start(described ? { kind, employee_id, note } : { kind, employee_id, group, justification })
      nav(`/runs/${run.run_id}`)
    } catch (err) {
      setError((err as Error).message)
      setBusy(false)
    }
  }

  return (
    <div className="max-w-xl">
      <Link to="/" className="text-sm text-slate-500 hover:underline">Back to inbox</Link>
      <div className="mt-1"><PageHeader title="Request access" /></div>
      {config?.ai_enabled && (
        <div className="mb-4 inline-flex gap-1 rounded-lg bg-slate-200/60 p-1">
          {[false, true].map((d) => (
            <button key={String(d)} aria-pressed={described === d} onClick={() => setDescribed(d)}
              className={`rounded-md px-3 py-1.5 text-sm ${described === d ? 'bg-white font-medium text-slate-900' : 'text-slate-600 hover:text-slate-900'}`}>{d ? 'Describe it' : 'Choose a group'}</button>
          ))}
        </div>
      )}
      <form className="card space-y-4 p-5" onSubmit={submit}>
        <label className="block text-sm font-medium text-slate-700">Person
          <select className="input mt-1" value={form.employee_id} onChange={set('employee_id')} required>
            <option value="">Choose someone</option>
            {employees.filter((e) => described || !e.start_date || e.start_date < '2027').map((e) => <option key={e.id} value={e.id}>{e.name}, {e.title}</option>)}
          </select>
        </label>
        {described ? (
          <label className="block text-sm font-medium text-slate-700">What they need
            <textarea className="input mt-1 h-24" value={form.note} onChange={set('note')} placeholder="Owen is covering refunds and Power BI reporting for Billing through January." required />
          </label>
        ) : (
          <>
            <label className="block text-sm font-medium text-slate-700">Group
              <select className="input mt-1" value={form.group} onChange={set('group')} required>
                <option value="">Choose a group</option>
                {Object.keys(config?.groups ?? {}).map((g) => <option key={g} value={g}>{g}</option>)}
              </select>
              {group && <span className="mt-1 block font-normal text-slate-500">{group.description}. {APPROVER[group.sensitivity] ?? 'No approval needed.'}</span>}
            </label>
            <label className="block text-sm font-medium text-slate-700">Reason
              <input className="input mt-1" value={form.justification} onChange={set('justification')} placeholder="Covering refunds while Greg is on leave" required />
            </label>
          </>
        )}
        {error && <ErrorNote message={error} />}
        {allowed
          ? <button className="btn-primary" disabled={busy}>{busy ? 'Sending...' : 'Send request'}</button>
          : <p className="text-sm text-slate-600">Only {who} can send this. Switch who you're acting as to continue.</p>}
      </form>
      {config && !config.ai_enabled && <p className="mt-3 text-sm text-slate-500">With AI on, you can also describe what someone needs in your own words.</p>}
    </div>
  )
}
