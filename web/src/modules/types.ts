import type { LucideIcon } from 'lucide-react'
import type { RouteObject } from 'react-router-dom'

export type ModuleKey = 'platform' | 'reports' | 'claims' | 'aftercare' | 'scribe' | 'infection' | 'physio' | 'eldercare'

export type ModuleTab = { label: string; to: string; icon: LucideIcon; end?: boolean }

/** What each module folder exports from its index.tsx */
export type ModuleDef = {
  key: ModuleKey
  name: string
  tagline: string
  icon: LucideIcon
  base: string // e.g. "/reports"
  tabs: ModuleTab[]
  routes: RouteObject[] // paths relative to base, e.g. { index: true }, { path: 'queue/:id' }
}
