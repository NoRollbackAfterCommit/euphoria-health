import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Lock } from 'lucide-react'
import { createContext, useContext, type ReactNode } from 'react'
import { api, tokenStore } from './api'

export type Me = {
  id: string
  full_name: string
  kind: 'staff' | 'patient' | 'family'
  roles: string[]
  language: string
  organisation: { id: string; name: string; city: string }
  /** module -> allowed actions ("view", "edit", "approve"), from core.role_permission */
  permissions: Record<string, string[]>
}

export type Action = 'view' | 'edit' | 'approve'

type Ctx = {
  me: Me | undefined; loading: boolean; signOut: () => void; hasRole: (...r: string[]) => boolean
  /** True when one of the user's roles allows `action` in `module`. The server enforces the same rule. */
  can: (module: string, action?: Action) => boolean
}
const AuthCtx = createContext<Ctx>({ me: undefined, loading: true, signOut: () => {}, hasRole: () => false, can: () => false })

/** Rail and pages: which module a path belongs to for access checks (platform admin pages need platform "view"). */
export function accessModuleForPath(pathname: string, moduleKey: string): string | null {
  if (moduleKey !== 'platform') return moduleKey
  return pathname.startsWith('/admin') ? 'platform' : null // suite home, my tasks and foundations are open to all staff
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['me'],
    queryFn: () => api<Me>('/auth/me'),
    enabled: !!tokenStore.get(),
    retry: false,
  })
  const signOut = () => {
    tokenStore.clear()
    qc.clear()
    location.href = '/sign-in'
  }
  const hasRole = (...r: string[]) => !!data && r.some((x) => data.roles.includes(x))
  const can = (module: string, action: Action = 'view') => !!data?.permissions?.[module]?.includes(action)
  return <AuthCtx.Provider value={{ me: data, loading: isLoading, signOut, hasRole, can }}>{children}</AuthCtx.Provider>
}

export const useAuth = () => useContext(AuthCtx)

/** Shows an approve control only to people whose roles allow "approve" in the module; others see who it is waiting for. */
export function IfCan({ module, action = 'approve', waitingFor, children }: { module: string; action?: Action; waitingFor?: string; children: ReactNode }) {
  const { can } = useAuth()
  if (can(module, action)) return <>{children}</>
  return (
    <div className="flex items-center gap-3 rounded-[16px] border border-line bg-white px-5 py-3.5 text-[14px] text-text2">
      <Lock className="size-4 text-text3" />
      <span>Waiting for {waitingFor ? <b className="text-midnight">{waitingFor}</b> : 'someone who can approve'}. Your role can view this but not approve it.</span>
    </div>
  )
}
