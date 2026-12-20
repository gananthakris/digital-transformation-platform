const STATUS: Record<string, [string, string]> = {
  running: ['Running', 'bg-sky-100 text-sky-800'],
  waiting_approval: ['Waiting for approval', 'bg-amber-100 text-amber-900'],
  failed: ['Failed', 'bg-red-100 text-red-800'],
  completed: ['Completed', 'bg-emerald-100 text-emerald-800'],
  cancelled: ['Abandoned', 'bg-slate-200 text-slate-700'],
  planning_failed: ['Could not plan', 'bg-red-100 text-red-800'],
}
export function StatusBadge({ status }: { status: string }) {
  const [label, cls] = STATUS[status] ?? [status, 'bg-slate-100 text-slate-700']
  return <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}>{label}</span>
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

export const when = (ts: string) => new Date(ts).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
