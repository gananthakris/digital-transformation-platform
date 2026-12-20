import { createContext, useContext, useEffect, useState } from 'react'
import { api, setApiPersona, type Config, type Persona } from './api'

type Ctx = { config: Config | null; me: Persona | null; setPersona: (id: string) => void; version: number }
const SessionContext = createContext<Ctx>({ config: null, me: null, setPersona: () => {}, version: 0 })

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [config, setConfig] = useState<Config | null>(null)
  const [pid, setPid] = useState(() => localStorage.getItem('persona') || 'riley')
  const [version, setVersion] = useState(0)
  useEffect(() => {
    api.config().then(setConfig).catch(() => setConfig(null))
  }, [])
  const setPersona = (id: string) => {
    localStorage.setItem('persona', id)
    setApiPersona(id)
    setPid(id)
    setVersion((v) => v + 1)
  }
  const me = config?.personas.find((p) => p.id === pid) ?? null
  return <SessionContext.Provider value={{ config, me, setPersona, version }}>{children}</SessionContext.Provider>
}

export const useSession = () => useContext(SessionContext)

export const PEOPLE: Record<string, string> = { riley: 'Riley Chen', morgan: 'Morgan Diaz', ash: 'Ash Patel', platform: 'Platform' }
