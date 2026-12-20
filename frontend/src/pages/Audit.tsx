import { useEffect, useState } from 'react'
import { api, type AuditEvent } from '../api'
import { useSession } from '../session'
import { AuditRow } from './Run'

export default function Audit() {
  const { version } = useSession()
  const [events, setEvents] = useState<AuditEvent[]>([])
  const [check, setCheck] = useState<{ intact: boolean; events: number; broken_at: number | null } | null>(null)
  useEffect(() => {
    api.audit().then(setEvents)
    api.verify().then(setCheck)
  }, [version])
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Audit log</h1>
          <p className="mt-1 max-w-2xl text-slate-600">
            Every decision and every system call, append-only. Each entry stores the hash of the one before it, so changing or deleting any entry breaks the chain.
          </p>
        </div>
        {check && (
          <div className={`rounded-lg px-4 py-2 text-sm font-medium ${check.intact ? 'bg-emerald-100 text-emerald-900' : 'bg-red-100 text-red-900'}`}>
            {check.intact ? `Chain intact across ${check.events} entries` : `Chain broken at entry ${check.broken_at}`}
          </div>
        )}
      </div>
      <div className="card overflow-x-auto">
        <table className="w-full">
          <thead className="border-b border-slate-200 bg-slate-50"><tr><th className="th">Time</th><th className="th">Who</th><th className="th">What</th><th className="th">Hash</th></tr></thead>
          <tbody className="divide-y divide-slate-100">{events.map((e) => <AuditRow key={e.id} e={e} showRun />)}</tbody>
        </table>
      </div>
    </div>
  )
}
