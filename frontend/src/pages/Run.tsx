import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { api, type AuditEvent, type RunDetail, type Step } from '../api'
import { PEOPLE, useSession } from '../session'
import { BlockSkeleton, ErrorNote, KIND, PageHeader, RiskBadge, StatusBadge, describe, when } from '../ui'

const STEP_STYLE: Record<string, string> = {
  done: 'border-emerald-500 bg-emerald-500 text-white',
  failed: 'border-red-500 bg-red-500 text-white',
  awaiting_approval: 'border-amber-500 bg-amber-100 text-amber-900',
  rejected: 'border-slate-400 bg-slate-200 text-slate-600',
  blocked: 'border-slate-800 bg-slate-800 text-white',
  pending: 'border-slate-300 bg-white text-slate-500',
}

function StepRow({ step, active, technical }: { step: Step; active: boolean; technical: boolean }) {
  const strike = step.status === 'rejected' || step.status === 'blocked'
  const decided = step.approved_by ? `Approved by ${PEOPLE[step.approved_by]}` : step.rejected_by ? `Rejected by ${PEOPLE[step.rejected_by]}` : ''
  return (
    <li className={`flex gap-3 px-5 py-3 text-sm ${active ? 'bg-amber-50' : ''}`}>
      <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-xs font-semibold ${STEP_STYLE[step.status] ?? STEP_STYLE.pending}`}>
        {step.status === 'done' ? '✓' : step.status === 'failed' ? '!' : step.id}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className={`font-medium break-words ${strike ? 'text-slate-500 line-through' : 'text-slate-900'}`}>{describe(step.tool, step.args)}</span>
          {step.risk !== 'low' && <RiskBadge risk={step.risk} />}
        </div>
        <p className="mt-0.5 text-slate-500">{step.reason}{decided && `. ${decided}`}{decided && step.decision_note && `: "${step.decision_note}"`}</p>
        {step.error && step.status === 'failed' && !active && <p className="mt-0.5 text-red-700">{step.error}</p>}
        {technical && (
          <p className="mt-1 text-xs break-words text-slate-500">
            <code>{step.server}.{step.tool}</code>. {step.rule}.{step.result && <> <code>{JSON.stringify(step.result)}</code></>}
          </p>
        )}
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
    <section className={`card p-5 ${approval ? 'border-amber-400' : 'border-red-400'}`}>
      <h2 className="flex flex-wrap items-center gap-2 font-semibold text-slate-900">
        {approval ? 'Approval needed' : `Step ${p.step.id} failed`}: {describe(p.step.tool, p.step.args)}
        {approval && <RiskBadge risk={p.step.risk} />}
      </h2>
      <p className="mt-1 text-sm text-slate-600">
        {approval ? <>Reason: {p.step.reason}. {p.step.approver} must approve.</> : <>{p.step.error} Finished steps won't run again.</>}
      </p>
      {run.can_act ? (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          {approval && <input className="input sm:max-w-sm" aria-label="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note (optional)" />}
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
        <p className="mt-3 text-sm text-slate-700">{run.why_not} Switch who you're acting as to continue.</p>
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
      <td className="td w-28 text-slate-500 tabular-nums md:w-auto md:whitespace-nowrap">{new Date(e.ts).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit' })}</td>
      <td className="td"><span className="font-medium">{EVENT[e.event] ?? e.event}</span> {what && <span className="break-words text-slate-600">{String(what)}</span>}
        {typeof d.note === 'string' && d.note && <span className="text-slate-500"> "{d.note}"</span>}
        {showRun && e.run_id && <Link to={`/runs/${e.run_id}`} className="ml-2 text-xs text-slate-500 hover:underline">{e.run_id}</Link>}
        <div className="text-xs text-slate-500 md:hidden">{PEOPLE[e.actor] ?? e.actor}</div>
      </td>
      <td className="td hidden whitespace-nowrap md:table-cell">{PEOPLE[e.actor] ?? e.actor}</td>
      <td className="td hidden lg:table-cell"><code className="text-xs text-slate-500" title={e.hash}>{e.hash.slice(0, 10)}</code></td>
    </tr>
  )
}

export default function RunPage() {
  const { id } = useParams()
  const { version } = useSession()
  const [run, setRun] = useState<RunDetail | null>(null)
  const [error, setError] = useState('')
  const [technical, setTechnical] = useState(false)
  const load = useCallback(() => {
    if (id) api.run(id).then(setRun).catch((e) => setError(e.message))
  }, [id])
  useEffect(load, [load, version])

  if (error) return <ErrorNote message={error} />
  if (!run) return <><BlockSkeleton className="h-16 max-w-md" /><BlockSkeleton className="mt-6 h-32" /><BlockSkeleton className="mt-6 h-96" /></>
  const emp = run.state.context?.employee
  const plan = run.state.plan ?? []
  const done = plan.filter((s) => s.status === 'done').length
  const checks = run.state.verification ?? []
  const failedChecks = checks.filter((c) => !c.ok)
  return (
    <>
      <Link to="/runs" className="text-sm text-slate-500 hover:underline">Back to runs</Link>
      <div className="mt-1">
        <PageHeader title={`${KIND[run.kind]}: ${run.subject_name ?? run.subject}`}
          subtitle={`${emp ? `${emp.title}, ${emp.department}. ` : ''}Started by ${PEOPLE[run.requested_by]}, ${when(run.created_at)}`}
          actions={<StatusBadge status={run.status} />} />
      </div>

      <div className="space-y-6">
        {run.pending && <Decision run={run} onDone={load} />}
        {run.state.note && <p className="text-sm text-slate-600">Request: "{run.state.note}"</p>}
        {run.state.summary && (
          <section className="card p-5 text-sm">
            <p className="font-medium text-slate-900">{run.state.summary}</p>
            {failedChecks.map((c) => <p key={c.check} className="mt-2 text-red-700">Check failed: {c.check}</p>)}
            {checks.length > failedChecks.length && (
              <details className="mt-2">
                <summary className="cursor-pointer text-slate-500 hover:text-slate-800">{checks.length - failedChecks.length} checks passed</summary>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-slate-600">{checks.filter((c) => c.ok).map((c) => <li key={c.check}>{c.check}</li>)}</ul>
              </details>
            )}
          </section>
        )}

        <section className="card overflow-hidden">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 border-b border-slate-200 px-5 py-3">
            <h2 className="font-semibold text-slate-900">Plan <span className="font-normal text-slate-500">{done} of {plan.length} done</span></h2>
            <button className="text-sm text-slate-500 hover:underline" aria-pressed={technical} onClick={() => setTechnical(!technical)}>{technical ? 'Hide' : 'Show'} technical details</button>
          </div>
          {technical && <p className="border-b border-slate-100 px-5 py-2 text-xs text-slate-500">Planned by {run.planner === 'agent' ? 'Claude' : 'the access catalog'}.{run.event_id && ` HR event ${run.event_id}.`}</p>}
          {run.state.planner_notes && <p className="border-b border-slate-100 px-5 py-3 text-sm text-slate-600">{run.state.planner_notes}</p>}
          <ol className="divide-y divide-slate-100">
            {plan.map((s) => <StepRow key={s.id} step={s} active={run.pending?.step.id === s.id} technical={technical} />)}
          </ol>
        </section>

        <details className="card overflow-hidden">
          <summary className="cursor-pointer px-5 py-3 font-semibold text-slate-900 hover:bg-slate-50">Audit log <span className="font-normal text-slate-500">{run.audit.length} entries</span></summary>
          <table className="w-full table-fixed border-t border-slate-200 md:table-auto"><tbody className="divide-y divide-slate-100">{run.audit.map((e) => <AuditRow key={e.id} e={e} />)}</tbody></table>
        </details>
      </div>
    </>
  )
}
