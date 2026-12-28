import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router'
import { api } from './api'
import { useSession } from './session'

export default function Layout() {
  const { config, me, setPersona, version } = useSession()
  const [waiting, setWaiting] = useState(0)
  useEffect(() => {
    const load = () => api.approvals().then((a) => setWaiting(a.length)).catch(() => {})
    load()
    const t = setInterval(load, 5000)
    return () => clearInterval(t)
  }, [version])

  const nav = [
    { to: '/', label: 'Inbox' },
    { to: '/runs', label: 'Runs' },
    { to: '/approvals', label: 'Approvals', count: waiting },
    { to: '/audit', label: 'Audit log' },
    { to: '/systems', label: 'Systems' },
  ]
  return (
    <div className="min-h-screen">
      <header className="bg-ink text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-3 px-5 py-3 sm:gap-x-8">
          <div className="flex items-center gap-2.5">
            <img src="/favicon.svg" alt="" className="h-8 w-8" />
            <div className="leading-tight">
              <div className="text-sm font-semibold">OpsFlow</div>
              <div className="text-xs text-slate-400">Kestrel Ridge Energy IT</div>
            </div>
          </div>
          <nav className="order-last -mx-1.5 flex w-full overflow-x-auto sm:order-none sm:mx-0 sm:w-auto sm:gap-1">
            {nav.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end={n.to === '/'}
                className={({ isActive }) => `whitespace-nowrap rounded-lg px-1.5 py-1.5 text-sm font-medium sm:px-3 ${isActive ? 'bg-white/15 text-white' : 'text-slate-300 hover:bg-white/10'}`}
              >
                {n.label}
                {!!n.count && <span className="ml-1 rounded-full bg-amber-500 px-1.5 text-xs font-semibold text-slate-900">{n.count}</span>}
              </NavLink>
            ))}
          </nav>
          <label className="ml-auto flex items-center gap-2 text-sm text-slate-300">
            <span className="max-sm:sr-only">Acting as</span>
            <select value={me?.id ?? ''} onChange={(e) => setPersona(e.target.value)} className="max-w-36 rounded-lg border border-slate-600 sm:max-w-none bg-slate-800 px-2 py-1.5 text-sm text-white">
              {config?.personas.map((p) => (
                <option key={p.id} value={p.id}>{p.name}, {p.title}</option>
              ))}
            </select>
          </label>
        </div>
        {config && (
          <div className="border-b border-amber-200 bg-amber-50 px-5 py-1.5 text-center text-xs text-amber-900">
            Demo with fictional data and simulated systems.{!config.ai_enabled && ' AI is off.'}
          </div>
        )}
      </header>
      <main className="mx-auto max-w-6xl px-5 py-6 sm:py-8">
        <Outlet />
      </main>
    </div>
  )
}
