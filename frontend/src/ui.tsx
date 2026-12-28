import type { ReactNode } from 'react'

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex gap-2">{actions}</div>}
    </div>
  )
}

export function ErrorNote({ message }: { message: string }) {
  return <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{message}</p>
}

const bar = 'animate-pulse rounded bg-slate-200/70'

/** Placeholder with the same shape as the table or list that replaces it. */
export function RowsSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div className="card divide-y divide-slate-100" role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex h-14 items-center justify-between gap-6 px-4">
          <div className={`${bar} h-3.5 w-2/5`} />
          <div className={`${bar} h-3.5 w-24`} />
        </div>
      ))}
    </div>
  )
}

export function BlockSkeleton({ className = 'h-40' }: { className?: string }) {
  return <div className={`${bar} rounded-xl ${className}`} role="status" aria-label="Loading" />
}
const STATUS: Record<string, [string, string]> = {
  running: ['Running', 'bg-sky-100 text-sky-800'],
  waiting_approval: ['Waiting for approval', 'bg-amber-100 text-amber-900'],
  failed: ['Failed', 'bg-red-100 text-red-800'],
  completed: ['Completed', ''],
  cancelled: ['Abandoned', 'bg-slate-200 text-slate-700'],
  planning_failed: ['Could not plan', 'bg-red-100 text-red-800'],
}
export function StatusBadge({ status }: { status: string }) {
  const [label, cls] = STATUS[status] ?? [status, 'bg-slate-100 text-slate-700']
  if (status === 'completed') return <span className="text-sm text-slate-600">{label}</span>
  return <span className={`inline-block rounded-full whitespace-nowrap px-2.5 py-0.5 text-xs font-medium ${cls}`}>{label}</span>
}

const RISK: Record<string, string> = {
  low: 'bg-slate-100 text-slate-600',
  high: 'bg-amber-100 text-amber-900',
  critical: 'bg-red-100 text-red-800',
  blocked: 'bg-slate-800 text-white',
}
export function RiskBadge({ risk }: { risk: string }) {
  return <span className={`inline-block rounded px-1.5 py-0.5 text-xs font-medium ${RISK[risk]}`}>{risk === 'blocked' ? 'Blocked' : `${risk[0].toUpperCase()}${risk.slice(1)} risk`}</span>
}

export const KIND: Record<string, string> = {
  onboarding: 'New hire',
  offboarding: 'Leaver',
  transfer: 'Transfer',
  access: 'Access request',
  custom: 'Free-text request',
}

export function describe(tool: string, args: Record<string, string>): string {
  switch (tool) {
    case 'create_account': return `Create account ${args.email}`
    case 'add_to_group': return `Add to ${args.group}`
    case 'remove_from_group': return `Remove from ${args.group}`
    case 'assign_license': return `Assign ${args.product}`
    case 'revoke_license': return `Revoke ${args.product}`
    case 'revoke_sessions': return 'Sign out of every session'
    case 'disable_account': return 'Disable account'
    case 'order_hardware': return `Order ${args.model}`
    case 'recover_hardware': return 'Recover company devices'
    case 'create_ticket': return `Ticket: ${args.summary}`
    default: return tool
  }
}

export const day = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
export const when = (ts: string) => new Date(ts).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
