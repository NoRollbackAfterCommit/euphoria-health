/** Data hooks for the library pages (all under /api/library). */
import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api } from '../../../lib/api'
import { isObj, listOf, num, type Concept, type KindCount, type Release, type Source, type Update } from './lib'

export const LIB = ['library'] as const

/** Library-wide numbers when the server sends them next to the sources (`stats` / `summary`). */
export type LibraryStats = {
  total: number | null; byKind: Record<string, number>; verified: number | null; verification: Record<string, number>; pendingReviews: number | null
}

function readStats(d: unknown): LibraryStats {
  const raw = isObj(d) ? (isObj(d.stats) ? d.stats : isObj(d.summary) ? d.summary : d) : {}
  const rec = (v: unknown): Record<string, number> => {
    const out: Record<string, number> = {}
    if (isObj(v)) for (const [k, x] of Object.entries(v)) { const n = num(x); if (n != null) out[k] = n }
    return out
  }
  const verification = rec(raw.verification ?? raw.by_verification)
  const total = num(raw.total ?? raw.total_items ?? raw.items)
  const verifiedN = num(raw.verified) ?? verification.verified ?? null
  const checked = Object.values(verification).reduce((a, b) => a + b, 0)
  const verifiedPct = num(raw.verified_pct) ?? (verifiedN != null && (checked || total) ? Math.round((verifiedN / (checked || total || 1)) * 100) : null)
  return { total, byKind: rec(raw.by_kind ?? raw.kinds), verified: verifiedPct, verification, pendingReviews: num(raw.pending_reviews ?? raw.staged) }
}

export function useSources() {
  return useQuery({
    queryKey: [...LIB, 'sources'],
    queryFn: async () => {
      const d = await api<unknown>('/library/sources')
      return { sources: listOf<Source>(d, 'sources'), stats: readStats(d) }
    },
  })
}

/** Item counts by kind and source: active, verified, to review (GET /library/kinds). */
export function useKinds() {
  return useQuery({ queryKey: [...LIB, 'kinds'], queryFn: async () => listOf<KindCount>(await api<unknown>('/library/kinds')) })
}

export function useReleases(source = '', status = '') {
  const qs = new URLSearchParams()
  if (source) qs.set('source', source)
  if (status) qs.set('status', status)
  return useQuery({
    queryKey: [...LIB, 'releases', source, status],
    queryFn: async () => listOf<Release>(await api<unknown>(`/library/releases${qs.size ? `?${qs}` : ''}`), 'releases'),
  })
}

export function useUpdates() {
  return useQuery({
    queryKey: [...LIB, 'updates'],
    queryFn: async () => listOf<Update>(await api<unknown>('/library/updates'), 'updates').map((u) => ({ ...u, id: u.adoption_id ?? u.id })),
  })
}

export function useSearch(q: string, kind = '', limit = 40, enabled = true) {
  const qs = new URLSearchParams({ q, limit: String(limit) })
  if (kind) qs.set('kind', kind)
  return useQuery({
    queryKey: [...LIB, 'search', q, kind, limit],
    queryFn: async () => listOf<Concept>(await api<unknown>(`/library/search?${qs}`), 'concepts'),
    enabled,
    placeholderData: (prev) => prev,
  })
}

export function useConcept(id: string | null) {
  return useQuery({ queryKey: [...LIB, 'concept', id], queryFn: () => api<Concept>(`/library/concepts/${id}`), enabled: !!id })
}

/** The value, settled for `ms` (typing in a search box). */
export function useDebounced<T>(v: T, ms = 250): T {
  const [d, setD] = useState(v)
  useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t) }, [v, ms])
  return d
}
