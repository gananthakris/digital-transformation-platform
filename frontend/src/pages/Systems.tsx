import { useCallback, useEffect, useState } from 'react'
import { api, type Systems as S } from '../api'
import { useSession } from '../session'

const NAMES: Record<string, string> = { hris: 'HR system', directory: 'Directory', itsm: 'Service desk' }

function Down({ v }: { v: unknown }) {
  return v && typeof v === 'object' && 'error' in v ? <p className="px-5 py-4 text-sm text-red-700">{(v as { error: string }).error}</p> : null
}

export default function Systems() {
  const { me, version } = useSession()
  const [data, setData] = useState<S | null>(null)
  const [error, setError] = useState('')
  const load = useCallback(() => {
    api.systems().then(setData)
  }, [])
  useEffect(load, [load, version])
  const admin = me?.role === 'it_manager' || me?.role === 'security'
  const run = async (fn: () => Promise<unknown>) => {
    setError('')
    try { await fn(); load() } catch (e) { setError((e as Error).message) }
  }
  if (!data) return <p className="text-slate-500">Loading</p>
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Systems</h1>
        <p className="mt-1 max-w-3xl text-slate-600">
          The simulated systems the platform drives. Each is a separate MCP server process; the platform only reaches them through their tools. This page reads them the same way.
        </p>
      </div>

      <section className="card p-5">
        <h2 className="font-semibold text-slate-900">Demo controls</h2>
        <p className="mb-3 text-sm text-slate-500">Take a system down to see a run fail, pause, and resume from the failed step once it is back.{!admin && ' Switch to the IT manager or Security to use these.'}</p>
        <div className="flex flex-wrap gap-2">
          {Object.entries(data.outages).map(([sys, down]) => (
            <button key={sys} disabled={!admin} onClick={() => run(() => api.outage(sys, !down))} className={down ? 'btn border border-red-300 bg-red-50 text-red-800' : 'btn-secondary'}>
              {NAMES[sys]}: {down ? 'down, bring back up' : 'up, take down'}
            </button>
          ))}
          <button disabled={!admin} onClick={() => confirm('Reset all simulated systems to the starting data? Runs and the audit log are kept.') && run(api.reset)} className="btn-secondary">Reset demo data</button>
        </div>
        {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
      </section>

      <section className="card overflow-hidden">
        <h2 className="border-b border-slate-200 px-5 py-3 font-semibold text-slate-900">Directory accounts</h2>
        <Down v={data.directory} />
        {Array.isArray(data.directory) && (
          <table className="w-full">
            <thead className="bg-slate-50"><tr><th className="th">Account</th><th className="th">Status</th><th className="th">Groups</th><th className="th">Licenses</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.directory.map((a) => (
                <tr key={a.email} className="align-top">
                  <td className="td"><div className="font-medium">{a.name}</div><div className="text-xs text-slate-500">{a.email}</div></td>
                  <td className="td"><span className={a.status === 'active' ? 'text-emerald-700' : 'text-slate-500'}>{a.status}</span></td>
                  <td className="td text-slate-600">{a.groups.join(', ') || 'None'}</td>
                  <td className="td text-slate-600">{a.licenses.join(', ') || 'None'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card overflow-hidden">
          <h2 className="border-b border-slate-200 px-5 py-3 font-semibold text-slate-900">Service desk tickets</h2>
          <Down v={data.itsm} />
          {Array.isArray(data.itsm) && (
            <ul className="divide-y divide-slate-100">
              {data.itsm.map((t) => <li key={t.id} className="px-5 py-3 text-sm"><span className="font-medium">{t.id}</span> {t.summary}</li>)}
              {data.itsm.length === 0 && <li className="px-5 py-3 text-sm text-slate-500">No tickets yet.</li>}
            </ul>
          )}
        </section>
        <section className="card overflow-hidden">
          <h2 className="border-b border-slate-200 px-5 py-3 font-semibold text-slate-900">Hardware</h2>
          <Down v={data.assets} />
          {Array.isArray(data.assets) && (
            <ul className="divide-y divide-slate-100">
              {data.assets.map((a) => <li key={a.id} className="px-5 py-3 text-sm"><span className="font-medium">{a.id}</span> {a.model} for {a.employee_id} <span className="text-slate-500">({a.status.replace('_', ' ')})</span></li>)}
            </ul>
          )}
        </section>
      </div>
    </div>
  )
}
