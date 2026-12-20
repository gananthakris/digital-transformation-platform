import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api, type Run } from '../api'
import { PEOPLE, useSession } from '../session'
import { KIND, StatusBadge, when } from '../ui'

export default function Runs() {
  const { version } = useSession()
  const [runs, setRuns] = useState<Run[]>([])
  useEffect(() => {
    api.runs().then(setRuns)
  }, [version])
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-slate-900">Runs</h1>
      <div className="card overflow-x-auto">
        <table className="w-full">
          <thead className="border-b border-slate-200 bg-slate-50">
            <tr><th className="th">Request</th><th className="th">Person</th><th className="th">Started by</th><th className="th">Status</th><th className="th">Updated</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {runs.map((r) => (
              <tr key={r.run_id} className="hover:bg-slate-50">
                <td className="td"><Link to={`/runs/${r.run_id}`} className="font-medium text-slate-900 hover:underline">{KIND[r.kind]}</Link><div className="text-xs text-slate-500">{r.event_id ?? r.run_id}</div></td>
                <td className="td">{r.subject_name ?? r.subject}</td>
                <td className="td text-slate-600">{PEOPLE[r.requested_by]}</td>
                <td className="td"><StatusBadge status={r.status} />{r.waiting_on && <div className="mt-0.5 text-xs text-slate-500">Needs {r.waiting_on}</div>}</td>
                <td className="td text-slate-500">{when(r.updated_at)}</td>
              </tr>
            ))}
            {runs.length === 0 && <tr><td className="td text-slate-500" colSpan={5}>No runs yet. Start one from the Inbox.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  )
}
