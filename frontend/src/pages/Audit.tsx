import { useEffect, useState } from 'react'
import { api, type AuditEvent } from '../api'
import { useSession } from '../session'
import { ErrorNote, PageHeader, RowsSkeleton } from '../ui'
import { AuditRow } from './Run'

export default function Audit() {
  const { version } = useSession()
  const [events, setEvents] = useState<AuditEvent[] | null>(null)
  const [error, setError] = useState('')
  const [check, setCheck] = useState<{ intact: boolean; events: number; broken_at: number | null } | null>(null)
  useEffect(() => {
    api.audit().then(setEvents).catch((e) => setError(e.message))
    api.verify().then(setCheck).catch(() => {})
  }, [version])
  return (
    <>
      <PageHeader title="Audit log" subtitle={!check ? 'Checking for changes...' : check.intact ? `${check.events} entries, none altered or deleted` : undefined} />
      {check && !check.intact && <div className="mb-4"><ErrorNote message={`Entry ${check.broken_at} was altered or deleted.`} /></div>}
      {error ? <ErrorNote message={error} /> : !events ? <RowsSkeleton rows={12} /> : (
        <div className="card overflow-hidden">
          <table className="w-full table-fixed md:table-auto">
            <thead className="border-b border-slate-200 bg-slate-50"><tr><th className="th w-28 md:w-auto">When</th><th className="th">Action</th><th className="th hidden md:table-cell">By</th><th className="th hidden lg:table-cell">Hash</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{events.map((e) => <AuditRow key={e.id} e={e} showRun />)}</tbody>
          </table>
        </div>
      )}
    </>
  )
}
