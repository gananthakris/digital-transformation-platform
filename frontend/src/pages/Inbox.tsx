import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, type Employee, type HrEvent } from '../api'
import { useSession } from '../session'
import { KIND, StatusBadge } from '../ui'

function Section({ title, hint, children }: { title: string; hint: string; children: React.ReactNode }) {
  return (
    <section className="card p-6">
      <h2 className="font-semibold text-slate-900">{title}</h2>
      <p className="mb-4 text-sm text-slate-500">{hint}</p>
      {children}
    </section>
  )
}

export default function Inbox() {
  const { config, me, version } = useSession()
  const nav = useNavigate()
  const [events, setEvents] = useState<HrEvent[]>([])
  const [employees, setEmployees] = useState<Employee[]>([])
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [access, setAccess] = useState({ employee_id: '', group: '', justification: '' })
  const [custom, setCustom] = useState({ employee_id: '', note: '' })

  useEffect(() => {
    api.events().then(setEvents).catch((e) => setError(e.message))
    api.employees().then(setEmployees).catch(() => {})
  }, [version])

  const may = (kind: string) => !!me && !!config?.can_start[kind]?.includes(me.role)
  const start = async (key: string, body: Record<string, string>) => {
    setBusy(key)
    setError('')
    try {
      const run = await api.start(body)
      nav(`/runs/${run.run_id}`)
    } catch (e) {
      setError((e as Error).message)
      setBusy('')
    }
  }
  const sensitive = (g: string) => config?.groups[g]?.sensitivity ?? ''

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Inbox</h1>
        <p className="mt-1 max-w-3xl text-slate-600">
          People changes from the HR system, ready to automate. Each run plans the work, asks the right person to approve anything risky,
          carries it out across the directory and service desk through MCP tools, then checks the result.
        </p>
      </div>
      {error && <p className="rounded-lg bg-red-50 px-4 py-2 text-sm text-red-800">{error}</p>}

      <Section title="From the HR system" hint="New hires, leavers and transfers that need IT work.">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="border-b border-slate-200">
              <tr><th className="th">Event</th><th className="th">Person</th><th className="th">Effective</th><th className="th">Status</th><th className="th" /></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {events.map((ev) => (
                <tr key={ev.id}>
                  <td className="td"><div className="font-medium">{KIND[ev.kind]}</div><div className="text-xs text-slate-500">{ev.id}</div></td>
                  <td className="td">
                    <div className="font-medium">{ev.employee?.name}</div>
                    <div className="text-xs text-slate-500">
                      {ev.kind === 'transfer' ? `${ev.employee?.title} to ${ev.details.new_title}` : `${ev.employee?.title}, ${ev.employee?.location}`}
                    </div>
                  </td>
                  <td className="td tabular-nums text-slate-600">{ev.effective_date}</td>
                  <td className="td">{ev.run ? <Link to={`/runs/${ev.run.run_id}`}><StatusBadge status={ev.run.status} /></Link> : <span className="text-sm text-slate-400">Not started</span>}</td>
                  <td className="td text-right">
                    {ev.run ? (
                      <Link to={`/runs/${ev.run.run_id}`} className="btn-secondary">Open</Link>
                    ) : (
                      <button className="btn-primary" disabled={!may(ev.kind) || !!busy} title={may(ev.kind) ? '' : `${me?.title} can't start ${KIND[ev.kind].toLowerCase()} runs`}
                        onClick={() => start(ev.id, { kind: ev.kind, event_id: ev.id })}>
                        {busy === ev.id ? 'Starting' : 'Start'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Request access" hint="Add someone to a group. Sensitive groups go to an approver.">
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); start('access', { kind: 'access', ...access }) }}>
            <label className="block text-sm font-medium text-slate-700">Person
              <select className="input mt-1" value={access.employee_id} onChange={(e) => setAccess({ ...access, employee_id: e.target.value })} required>
                <option value="">Choose someone</option>
                {employees.filter((e) => !e.start_date || e.start_date < '2027').map((e) => <option key={e.id} value={e.id}>{e.name}, {e.title}</option>)}
              </select>
            </label>
            <label className="block text-sm font-medium text-slate-700">Group
              <select className="input mt-1" value={access.group} onChange={(e) => setAccess({ ...access, group: e.target.value })} required>
                <option value="">Choose a group</option>
                {Object.entries(config?.groups ?? {}).map(([g, v]) => <option key={g} value={g}>{g} ({v.sensitivity})</option>)}
              </select>
              {access.group && <span className="mt-1 block text-xs font-normal text-slate-500">{config?.groups[access.group].description}.{' '}
                {sensitive(access.group) === 'critical' ? 'Security must approve.' : sensitive(access.group) === 'high' ? 'The IT manager or Security must approve.' : 'No approval needed.'}</span>}
            </label>
            <label className="block text-sm font-medium text-slate-700">Why
              <input className="input mt-1" value={access.justification} onChange={(e) => setAccess({ ...access, justification: e.target.value })} placeholder="Covering refunds while Greg is on leave" required />
            </label>
            <button className="btn-primary" disabled={!may('access') || !!busy}>{busy === 'access' ? 'Submitting' : 'Submit request'}</button>
          </form>
        </Section>

        <Section title="Describe what you need" hint={config?.ai_enabled ? 'Claude plans it from the available tools; policy still decides what needs approval.' : 'Needs the AI planner, which is off in this deployment.'}>
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); start('custom', { kind: 'custom', ...custom }) }}>
            <label className="block text-sm font-medium text-slate-700">Person
              <select className="input mt-1" value={custom.employee_id} onChange={(e) => setCustom({ ...custom, employee_id: e.target.value })} required disabled={!config?.ai_enabled}>
                <option value="">Choose someone</option>
                {employees.map((e) => <option key={e.id} value={e.id}>{e.name}, {e.title}</option>)}
              </select>
            </label>
            <label className="block text-sm font-medium text-slate-700">Request
              <textarea className="input mt-1 h-24" value={custom.note} onChange={(e) => setCustom({ ...custom, note: e.target.value })} disabled={!config?.ai_enabled}
                placeholder="Owen is covering refunds and Power BI reporting for Billing through January." required />
            </label>
            <button className="btn-primary" disabled={!config?.ai_enabled || !may('custom') || !!busy}>{busy === 'custom' ? 'Planning' : 'Plan it'}</button>
            {config?.ai_enabled && !may('custom') && <p className="text-xs text-slate-500">Only the IT manager or Security can submit free-text requests.</p>}
          </form>
        </Section>
      </div>
    </div>
  )
}
