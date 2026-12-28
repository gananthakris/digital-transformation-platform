import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, type HrEvent } from '../api'
import { useSession } from '../session'
import { ErrorNote, KIND, PageHeader, RowsSkeleton, StatusBadge, day } from '../ui'

export default function Inbox() {
  const { config, me, version } = useSession()
  const nav = useNavigate()
  const [events, setEvents] = useState<HrEvent[] | null>(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    api.events().then(setEvents).catch((e) => setError(e.message))
  }, [version])

  const may = (kind: string) => !!me && !!config?.can_start[kind]?.includes(me.role)
  const start = async (ev: HrEvent) => {
    setBusy(ev.id)
    setError('')
    try {
      const run = await api.start({ kind: ev.kind, event_id: ev.id })
      nav(`/runs/${run.run_id}`)
    } catch (e) {
      setError((e as Error).message)
      setBusy('')
    }
  }
  const blocked = me && events?.find((ev) => !ev.run && !may(ev.kind))
  const starters = blocked && config?.personas.filter((p) => config.can_start[blocked.kind]?.includes(p.role)).map((p) => p.name).join(' or ')

  return (
    <>
      <PageHeader title="Inbox" subtitle={blocked ? `Only ${starters} can start these runs. Switch who you're acting as to continue.` : 'New hires, leavers and transfers from HR'}
        actions={<Link to="/request" className="btn-primary">Request access</Link>} />
      {error && <div className="mb-4"><ErrorNote message={error} /></div>}
      {!events ? !error && <RowsSkeleton rows={5} /> : (
        <div className="card overflow-hidden">
          <table className="w-full">
            <thead className="border-b border-slate-200 bg-slate-50">
              <tr><th className="th">Person</th><th className="th hidden md:table-cell">Request</th><th className="th hidden md:table-cell">Effective</th><th className="th hidden md:table-cell">Status</th><th className="th"><span className="sr-only">Action</span></th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {events.map((ev) => (
                <tr key={ev.id}>
                  <td className="td">
                    <div className="font-medium">{ev.employee?.name}</div>
                    <div className="text-xs text-slate-500">
                      {ev.kind === 'transfer' ? `${ev.employee?.title} to ${ev.details.new_title}` : `${ev.employee?.title}, ${ev.employee?.location}`}
                    </div>
                    <div className="mt-1 text-xs text-slate-500 md:hidden">{KIND[ev.kind]}, {day(ev.effective_date)}</div>
                    {ev.run && <div className="mt-1 md:hidden"><StatusBadge status={ev.run.status} /></div>}
                  </td>
                  <td className="td hidden md:table-cell">{KIND[ev.kind]}<div className="text-xs text-slate-500">{ev.id}</div></td>
                  <td className="td hidden text-slate-600 md:table-cell">{day(ev.effective_date)}</td>
                  <td className="td hidden md:table-cell">{ev.run ? <StatusBadge status={ev.run.status} /> : <span className="text-slate-600">Not started</span>}</td>
                  <td className="td text-right">
                    {ev.run ? <Link to={`/runs/${ev.run.run_id}`} aria-label={`Open run for ${ev.employee?.name}`} className="btn-secondary whitespace-nowrap">Open run</Link>
                      : may(ev.kind) && (
                        <button className="btn-secondary whitespace-nowrap" disabled={!!busy} aria-label={`Start run for ${ev.employee?.name}`} onClick={() => start(ev)}>
                          {busy === ev.id ? 'Starting...' : 'Start run'}
                        </button>
                      )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
