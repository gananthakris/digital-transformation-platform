import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, type Run } from '../api'
import { PEOPLE, useSession } from '../session'
import { ErrorNote, KIND, PageHeader, RowsSkeleton, StatusBadge, when } from '../ui'

export default function Runs() {
  const { version } = useSession()
  const nav = useNavigate()
  const [runs, setRuns] = useState<Run[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    api.runs().then(setRuns).catch((e) => setError(e.message))
  }, [version])
  return (
    <>
      <PageHeader title="Runs" />
      {error ? <ErrorNote message={error} /> : !runs ? <RowsSkeleton rows={5} /> : <div className="card overflow-hidden">
        <table className="w-full">
          <thead className="border-b border-slate-200 bg-slate-50">
            <tr><th className="th">Person</th><th className="th hidden md:table-cell">Request</th><th className="th hidden md:table-cell">Started by</th><th className="th">Status</th><th className="th hidden md:table-cell">Updated</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {runs.map((r) => (
              <tr key={r.run_id} className="cursor-pointer hover:bg-slate-50" onClick={() => nav(`/runs/${r.run_id}`)}>
                <td className="td"><Link to={`/runs/${r.run_id}`} className="font-medium text-slate-900 hover:underline">{r.subject_name ?? r.subject}</Link><div className="text-xs text-slate-500 md:hidden">{KIND[r.kind]}</div></td>
                <td className="td hidden md:table-cell">{KIND[r.kind]}<div className="text-xs text-slate-500">{r.event_id ?? r.run_id}</div></td>
                <td className="td hidden text-slate-600 md:table-cell">{PEOPLE[r.requested_by]}</td>
                <td className="td"><StatusBadge status={r.status} />{r.waiting_on && <div className="mt-0.5 text-xs text-slate-500">Needs {r.waiting_on}</div>}</td>
                <td className="td hidden text-slate-600 md:table-cell">{when(r.updated_at)}</td>
              </tr>
            ))}
            {runs.length === 0 && <tr><td className="td text-slate-500" colSpan={5}>No runs yet. Start one from the Inbox.</td></tr>}
          </tbody>
        </table>
      </div>}
    </>
  )
}
