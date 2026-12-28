import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api, type Run, type Step } from '../api'
import { PEOPLE, useSession } from '../session'
import { ErrorNote, KIND, PageHeader, RiskBadge, RowsSkeleton, describe, when } from '../ui'

export default function Approvals() {
  const { version } = useSession()
  const [items, setItems] = useState<(Run & { step: Step })[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    api.approvals().then(setItems).catch((e) => setError(e.message))
  }, [version])
  return (
    <>
      <PageHeader title="Approvals" subtitle="Someone else has to approve runs you started" />
      {error ? <ErrorNote message={error} /> : !items ? <RowsSkeleton rows={3} /> : items.length === 0 ? <p className="card p-6 text-sm text-slate-600">Nothing waiting for you.</p> : (
        <div className="card divide-y divide-slate-100 overflow-hidden">
          {items.map((r) => (
            <Link key={r.run_id} to={`/runs/${r.run_id}`} className="flex items-center justify-between gap-4 px-4 py-3 text-sm hover:bg-slate-50">
              <div>
                <div className="flex flex-wrap items-center gap-2"><span className="font-medium text-slate-900">{describe(r.step.tool, r.step.args)}</span><RiskBadge risk={r.step.risk} /></div>
                <div className="mt-0.5 text-slate-600">{KIND[r.kind]}, {r.subject_name}. Started by {PEOPLE[r.requested_by]}, {when(r.updated_at)}</div>
              </div>
              <span className="btn-secondary">Review</span>
            </Link>
          ))}
        </div>
      )}
    </>
  )
}
