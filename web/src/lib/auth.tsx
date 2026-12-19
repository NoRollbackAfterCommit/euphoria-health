import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, type ReactNode } from 'react'
import { api, tokenStore } from './api'

export type Me = {
  id: string
  full_name: string
  kind: 'staff' | 'patient' | 'family'
  roles: string[]
  language: string
  organisation: { id: string; name: string; city: string }
}

type Ctx = { me: Me | undefined; loading: boolean; signOut: () => void; hasRole: (...r: string[]) => boolean }
const AuthCtx = createContext<Ctx>({ me: undefined, loading: true, signOut: () => {}, hasRole: () => false })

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
  return <AuthCtx.Provider value={{ me: data, loading: isLoading, signOut, hasRole }}>{children}</AuthCtx.Provider>
}

export const useAuth = () => useContext(AuthCtx)
