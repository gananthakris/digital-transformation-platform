import { useCallback, useEffect, useState } from 'react'
import { api, type Employee, type Systems as S } from '../api'
import { useSession } from '../session'
import { BlockSkeleton, ErrorNote, PageHeader, RowsSkeleton } from '../ui'

const NAMES: Record<string, string> = { hris: 'HR system', directory: 'Directory', itsm: 'Service desk' }

function Down({ v }: { v: unknown }) {
  return v && typeof v === 'object' && 'error' in v ? <p className="px-5 py-4 text-sm text-red-700">{(v as { error: string }).error}</p> : null
}

export default function Systems() {
  const { me, version } = useSession()
  const [data, setData] = useState<S | null>(null)
  const [people, setPeople] = useState<Employee[]>([])
  const [error, setError] = useState('')
  const load = useCallback(() => {
    api.systems().then(setData).catch((e) => setError(e.message))
    api.employees().then(setPeople).catch(() => {})
  }, [])
  useEffect(load, [load, version])
  const admin = me?.role === 'it_manager' || me?.role === 'security'
  const run = async (fn: () => Promise<unknown>) => {
    setError('')
    try { await fn(); load() } catch (e) { setError((e as Error).message) }
  }
  if (!data) return <><PageHeader title="Systems" />{error ? <ErrorNote message={error} /> : <><BlockSkeleton className="h-44" /><div className="mt-6"><RowsSkeleton rows={5} /></div></>}</>
  const person = (id: string) => people.find((p) => p.id === id)?.name ?? id
  return (
    <div className="space-y-6">
      <PageHeader title="Systems" subtitle={admin ? 'Take one down to see a run pause, then resume once it is back' : "Switch to the IT manager or Security to take a system down"}
        actions={admin && <button onClick={() => confirm('Reset all simulated systems to the starting data? Runs and the audit log are kept.') && run(api.reset)} className="btn-secondary">Reset demo data</button>} />
      {error && <ErrorNote message={error} />}
      <ul className="card divide-y divide-slate-100">
        {Object.entries(data.outages).map(([sys, down]) => (
          <li key={sys} className="flex h-14 items-center justify-between gap-4 px-5 text-sm">
            <span><span className="font-medium text-slate-900">{NAMES[sys]}</span> <span className={down ? 'font-medium text-red-700' : 'text-slate-500'}>{down ? 'Down' : 'Running'}</span></span>
            {admin && <button aria-label={`${down ? 'Bring back' : 'Take down'} ${NAMES[sys]}`} onClick={() => run(() => api.outage(sys, !down))} className="btn-secondary">{down ? 'Bring back' : 'Take down'}</button>}
          </li>
        ))}
      </ul>

      <section className="card overflow-hidden">
        <h2 className="border-b border-slate-200 px-5 py-3 font-semibold text-slate-900">Directory accounts</h2>
        <Down v={data.directory} />
        {Array.isArray(data.directory) && (
          <table className="w-full">
            <thead className="bg-slate-50"><tr><th className="th">Account</th><th className="th">Status</th><th className="th hidden md:table-cell">Groups</th><th className="th hidden md:table-cell">Licenses</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.directory.map((a) => (
                <tr key={a.email} className="align-top">
                  <td className="td"><div className="font-medium">{a.name}</div><div className="text-xs break-all text-slate-500">{a.email}</div>
                    <div className="mt-1 text-xs text-slate-500 md:hidden">{[...a.groups, ...a.licenses].join(', ') || 'No access'}</div></td>
                  <td className="td capitalize text-slate-600">{a.status}</td>
                  <td className="td hidden text-slate-600 md:table-cell">{a.groups.join(', ') || 'None'}</td>
                  <td className="td hidden text-slate-600 md:table-cell">{a.licenses.join(', ') || 'None'}</td>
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
              {data.assets.map((a) => <li key={a.id} className="px-5 py-3 text-sm"><span className="font-medium">{a.id}</span> {a.model} for {person(a.employee_id)} <span className="text-slate-500">({a.status.replace('_', ' ')})</span></li>)}
            </ul>
          )}
        </section>
      </div>
    </div>
  )
}
