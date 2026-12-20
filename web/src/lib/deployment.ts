import { useQuery } from '@tanstack/react-query'
import { api } from './api'

/** What `/api/health?probe=false` says about where this server runs and whether its AI engines are real. */
export type DeploymentInfo = { deployment: 'hospital' | 'cloud'; ai_mode: 'local' | 'partial' | 'stub' }

export type Deployment = {
  /** False until the server has answered: show no location claim at all rather than a wrong one. */
  known: boolean
  /** A hosted (cloud) staging or demo server: never claim "nothing leaves the hospital". */
  cloud: boolean
  /** Every AI engine is on its built-in demonstration stub: never claim "local AI running". */
  demoAI: boolean
  /** Only on a hospital's own server with real engines may the UI say AI runs inside the hospital network. */
  hospitalAI: boolean
}

/** Public and cheap (no engine probing), so the sign-in page can read it before anyone signs in. */
export function useDeployment(): Deployment {
  const q = useQuery({
    queryKey: ['deployment'],
    queryFn: () => api<DeploymentInfo>('/health?probe=false'),
    staleTime: Infinity,
    retry: false,
  })
  const d = q.data
  if (!d) return { known: false, cloud: false, demoAI: false, hospitalAI: false }
  const cloud = d.deployment === 'cloud'
  const demoAI = d.ai_mode === 'stub'
  return { known: true, cloud, demoAI, hospitalAI: !cloud && !demoAI }
}
