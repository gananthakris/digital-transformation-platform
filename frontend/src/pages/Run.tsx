import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { api, type AuditEvent, type RunDetail, type Step } from '../api'
import { PEOPLE, useSession } from '../session'
import { KIND, RiskBadge, StatusBadge, describe, when } from '../ui'

const STEP_STYLE: Record<string, string> = {
  done: 'border-emerald-500 bg-emerald-500 text-white',
  failed: 'border-red-500 bg-red-500 text-white',
  awaiting_approval: 'border-amber-500 bg-amber-100 text-amber-900',
  rejected: 'border-slate-400 bg-slate-200 text-slate-600',
  blocked: 'border-slate-800 bg-slate-800 text-white',
  pending: 'border-slate-300 bg-white text-slate-500',
}

function StepRow({ step, active }: { step: Step; active: boolean }) {
  const strike = step.status === 'rejected' || step.status === 'blocked'
  return (
    <li className={`flex gap-4 px-5 py-3.5 ${active ? 'bg-amber-50' : ''}`}>
      <span className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border-2 text-xs font-semibold ${STEP_STYLE[step.status] ?? STEP_STYLE.pending}`}>
        {step.status === 'done' ? '✓' : step.status === 'failed' ? '!' : step.id}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`font-medium ${strike ? 'text-slate-400 line-through' : 'text-slate-900'}`}>{describe(step.tool, step.args)}</span>
          {step.risk !== 'low' && <RiskBadge risk={step.risk} />}
        </div>
        <div className="mt-0.5 text-xs text-slate-500">
          <code className="text-slate-600">{step.server}.{step.tool}</code>. {step.reason}.
          {step.risk !== 'low' && <> {step.rule}.</>}
        </div>
        {step.approved_by && <div className="mt-1 text-xs text-emerald-800">Approved by {PEOPLE[step.approved_by]}{step.decision_note ? `: "${step.decision_note}"` : ''}</div>}
        {step.rejected_by && <div className="mt-1 text-xs text-slate-700">Rejected by {PEOPLE[step.rejected_by]}{step.decision_note ? `: "${step.decision_note}"` : ''}</div>}
        {step.error && step.status === 'failed' && <div className="mt-1 text-xs text-red-700">{step.error}</div>}
        {step.result && <div className="mt-1 truncate text-xs text-slate-400">{JSON.stringify(step.result)}</div>}
      </div>
    </li>
  )
}

function Decision({ run, onDone }: { run: RunDetail; onDone: () => void }) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const p = run.pending!
  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true)
    setError('')
    try {
      await fn()
      setNote('')
      onDone()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const approval = p.type === 'approval'
  return (
    <section className={`card border-2 p-5 ${approval ? 'border-amber-400' : 'border-red-400'}`}>
      <h2 className="font-semibold text-slate-900">{approval ? `Approval needed: ${describe(p.step.tool, p.step.args)}` : `Step ${p.step.id} failed: ${describe(p.step.tool, p.step.args)}`}</h2>
      <p className="mt-1 text-sm text-slate-600">
        {approval ? <>{p.step.rule}. Needs {p.step.approver}. Reason given: {p.step.reason}.</> : <>{p.step.error} Steps before this one are finished and won't run again.</>}
      </p>
      {run.can_act ? (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          {approval && <input className="input max-w-sm" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note for the audit log (optional)" />}
          {approval ? (
            <>
              <button className="btn-approve" disabled={busy} onClick={() => act(() => api.decide(run.run_id, true, note))}>Approve</button>
              <button className="btn-reject" disabled={busy} onClick={() => act(() => api.decide(run.run_id, false, note))}>Reject</button>
            </>
          ) : (
            <>
              <button className="btn-primary" disabled={busy} onClick={() => act(() => api.retry(run.run_id))}>Retry from step {p.step.id}</button>
              <button className="btn-reject" disabled={busy} onClick={() => act(() => api.abandon(run.run_id))}>Abandon run</button>
            </>
          )}
        </div>
      ) : (
        <p className="mt-3 rounded-lg bg-slate-100 px-3 py-2 text-sm text-slate-700">{run.why_not} Switch who you're acting as to continue.</p>
      )}
      {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
    </section>
  )
}

const EVENT: Record<string, string> = {
  'run.started': 'Started the run', 'context.loaded': 'Read HR and directory records', 'plan.created': 'Planned the work',
  'planner.fallback': 'AI planner unavailable; used the access catalog', 'approval.requested': 'Asked for approval',
  'step.approved': 'Approved', 'step.rejected': 'Rejected', 'approval.denied': 'Tried to approve without permission',
  'tool.called': 'Called', 'tool.succeeded': 'Succeeded', 'tool.failed': 'Failed', 'step.retry': 'Retried',
  'step.blocked': 'Blocked by policy', 'run.verified': 'Checked the systems', 'run.completed': 'Finished',
  'run.abandoned': 'Abandoned the run', 'run.crashed': 'Crashed', 'run.resumed': 'Resumed from checkpoint', 'plan.failed': 'Could not plan',
}

export function AuditRow({ e, showRun = false }: { e: AuditEvent; showRun?: boolean }) {
  const d = e.detail as Record<string, unknown>
  const what = (d.tool as string) ?? (d.error as string) ?? (d.summary as string) ?? ''
  return (
    <tr className="align-top">
      <td className="td whitespace-nowrap text-slate-500 tabular-nums">{new Date(e.ts).toLocaleTimeString()}</td>
      <td className="td whitespace-nowrap">{PEOPLE[e.actor] ?? e.actor}</td>
      <td className="td"><span className="font-medium">{EVENT[e.event] ?? e.event}</span> {what && <span className="text-slate-600">{String(what)}</span>}
        {typeof d.note === 'string' && d.note && <span className="text-slate-500"> "{d.note}"</span>}
        {showRun && e.run_id && <Link to={`/runs/${e.run_id}`} className="ml-2 text-xs text-slate-400 hover:underline">{e.run_id}</Link>}
      </td>
      <td className="td"><code className="text-xs text-slate-400" title={e.hash}>{e.hash.slice(0, 10)}</code></td>
    </tr>
  )
}

export default function RunPage() {
  const { id } = useParams()
  const { version } = useSession()
  const [run, setRun] = useState<RunDetail | null>(null)
  const [error, setError] = useState('')
  const load = useCallback(() => {
    if (id) api.run(id).then(setRun).catch((e) => setError(e.message))
  }, [id])
  useEffect(load, [load, version])

  if (error) return <p className="text-slate-600">{error}</p>
  if (!run) return <p className="text-slate-500">Loading</p>
  const emp = run.state.context?.employee
  const plan = run.state.plan ?? []
  const done = plan.filter((s) => s.status === 'done').length
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to="/runs" className="text-sm text-slate-500 hover:underline">Runs</Link>
          <h1 className="mt-1 text-2xl font-semibold text-slate-900">{KIND[run.kind]}: {run.subject_name ?? run.subject}</h1>
          <p className="mt-1 text-sm text-slate-600">
            {emp && <>{emp.title}, {emp.department}. </>}Started by {PEOPLE[run.requested_by]} {when(run.created_at)}
            {run.event_id && <> from {run.event_id}</>}. Planned by {run.planner === 'agent' ? 'Claude' : 'the access catalog'}.
          </p>
          {run.state.note && <p className="mt-1 text-sm text-slate-600">Request: "{run.state.note}"</p>}
        </div>
        <StatusBadge status={run.status} />
      </div>

      {run.pending && <Decision run={run} onDone={load} />}
      {run.state.summary && (
        <section className={`card p-5 ${run.status === 'completed' ? 'border-emerald-300' : ''}`}>
          <p className="font-medium text-slate-900">{run.state.summary}</p>
          {run.state.verification && run.state.verification.length > 0 && (
            <ul className="mt-3 flex flex-wrap gap-2">
              {run.state.verification.map((c) => (
                <li key={c.check} className={`rounded-full px-2.5 py-0.5 text-xs ${c.ok ? 'bg-emerald-50 text-emerald-800' : 'bg-red-50 text-red-800'}`}>{c.ok ? '✓' : '✗'} {c.check}</li>
              ))}
            </ul>
          )}
        </section>
      )}
      {run.state.planner_notes && <p className="text-sm text-slate-600">Planner notes: {run.state.planner_notes}</p>}

      <div className="grid gap-6 lg:grid-cols-[1.1fr_1fr]">
        <section className="card overflow-hidden">
          <div className="flex items-baseline justify-between border-b border-slate-200 px-5 py-3">
            <h2 className="font-semibold text-slate-900">Plan</h2>
            <span className="text-sm text-slate-500">{done} of {plan.length} done</span>
          </div>
          <ol className="divide-y divide-slate-100">
            {plan.map((s) => <StepRow key={s.id} step={s} active={run.pending?.step.id === s.id} />)}
          </ol>
        </section>
        <section className="card overflow-hidden">
          <div className="border-b border-slate-200 px-5 py-3">
            <h2 className="font-semibold text-slate-900">Audit trail</h2>
            <p className="text-xs text-slate-500">Every step, stored in {run.audit.length ? 'a hash-chained log' : 'the audit log'}.</p>
          </div>
          <div className="max-h-[560px] overflow-y-auto">
            <table className="w-full"><tbody className="divide-y divide-slate-100">{run.audit.map((e) => <AuditRow key={e.id} e={e} />)}</tbody></table>
          </div>
        </section>
      </div>
    </div>
  )
}
