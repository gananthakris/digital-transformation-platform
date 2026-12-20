import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api, type Run, type Step } from '../api'
import { PEOPLE, useSession } from '../session'
import { KIND, RiskBadge, describe, when } from '../ui'

export default function Approvals() {
  const { me, version } = useSession()
  const [items, setItems] = useState<(Run & { step: Step })[]>([])
  useEffect(() => {
    api.approvals().then(setItems)
  }, [version])
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Approvals</h1>
        <p className="mt-1 text-slate-600">Steps waiting for {me?.name}. Runs you started yourself are left out: someone else has to approve those.</p>
      </div>
      <div className="space-y-3">
        {items.map((r) => (
          <Link key={r.run_id} to={`/runs/${r.run_id}`} className="card flex flex-wrap items-center justify-between gap-3 p-5 hover:border-slate-400">
            <div>
              <div className="flex items-center gap-2"><span className="font-medium text-slate-900">{describe(r.step.tool, r.step.args)}</span><RiskBadge risk={r.step.risk} /></div>
              <div className="mt-1 text-sm text-slate-600">{KIND[r.kind]} for {r.subject_name}. {r.step.rule}. Asked by {PEOPLE[r.requested_by]} {when(r.updated_at)}.</div>
            </div>
            <span className="btn-secondary">Review</span>
          </Link>
        ))}
        {items.length === 0 && <p className="card p-8 text-center text-slate-500">Nothing waiting for you.</p>}
      </div>
    </div>
  )
}
