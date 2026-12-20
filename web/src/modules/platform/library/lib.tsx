/** Clinical library: API types, safe readers for kind-specific properties, colours and icons. */
import {
  AlertTriangle, Activity, Atom, BookA, BookOpen, Bug, CheckCircle2, CircleHelp, ClipboardList, FileCode2, FlaskConical, Globe2,
  KeyRound, Library as LibraryIcon, MessageSquareText, Network, Pill, RefreshCw, Rss, Ruler, ScanLine, ShieldAlert, Sparkles,
  Stethoscope, XCircle, type LucideIcon,
} from 'lucide-react'
import type { Status } from '../../../components/ui'
import { moduleTheme } from '../../theme'
import type { ModuleKey } from '../../types'

/* ---------------------------------------------------------------- Types (docs/LIBRARY.md, backend/app/modules/library.py) */

export type Json = string | number | boolean | null | Json[] | { [k: string]: Json }
export type JsonObj = { [k: string]: Json }
export type Labels = { bn?: string | null; hi?: string | null; [k: string]: string | null | undefined }
export type Ref = { system: string; code: string; display?: string | null; official_display?: string | null; official_status?: string | null }

export type Source = {
  key: string; name: string; publisher?: string | null; url?: string | null; licence?: string | null; adapter?: string | null
  enabled?: boolean; needs_credentials?: boolean; update_every_days?: number | null
  last_checked_at?: string | null; last_error?: string | null; last_release_id?: string | null
  status?: string | null; version?: string | null; items?: number | null; item_count?: number | null
  accepts_upload?: boolean; uploads?: boolean; can_upload?: boolean; can_check?: boolean; configured?: boolean
  pending_releases?: number | null; staged?: number | null; check_requested_at?: string | null; published_at?: string | null
  /** 'codes' (official terminology) or 'clinical' (Euphoria content packs) */
  kind?: string | null
}

export type KindCount = { kind: string; source_key: string; active: number; verified: number; to_review: number }

export type Concept = {
  id: string; source_key: string; kind: string; code: string; display: string; labels?: Labels | null
  definition?: string | null; properties?: JsonObj | null; refs?: Ref[] | null; synonyms?: string[] | null
  status?: string | null; verification?: string | null; version?: string | null; adopted?: boolean | null; adoptable?: boolean | null
  history?: { release_id: string; version: string; published_at?: string | null; status: string; change: string }[]
  adoption?: { id: string; adopted_version?: string | null; pending_version?: string | null; status: string } | null
}

export type Counts = { added?: number; changed?: number; retired?: number; total?: number; [k: string]: number | undefined }
export type Change = { id?: string; code: string; display?: string | null; kind?: string | null; change: 'added' | 'changed' | 'retired' | string; before?: JsonObj | null; after?: JsonObj | null }
export type Release = {
  id: string; source_key: string; source_name?: string | null; version: string; released_on?: string | null; fetched_at?: string | null
  checksum?: string | null; status: string; counts?: Counts | null; notes?: string | null
  approved_by?: string | null; approved_by_name?: string | null; approved_at?: string | null; changes?: Change[]
}

export type Update = {
  id: string; adoption_id?: string; concept_id: string; kind: string; code: string; display: string; source_key?: string | null
  target_table?: string | null; adopted_version?: string | null; pending_version?: string | null; status?: string | null; changed_fields?: string[]
  before?: JsonObj | null; after?: JsonObj | null
}

/** Lists come back either as a bare array or as `{items: [...]}` (or a named key); accept both. */
export function listOf<T>(d: unknown, ...keys: string[]): T[] {
  if (Array.isArray(d)) return d as T[]
  if (d && typeof d === 'object') {
    for (const k of [...keys, 'items', 'results']) {
      const v = (d as Record<string, unknown>)[k]
      if (Array.isArray(v)) return v as T[]
    }
  }
  return []
}

/* ---------------------------------------------------------------- Safe property readers */

export const isObj = (v: unknown): v is JsonObj => !!v && typeof v === 'object' && !Array.isArray(v)
export const str = (v: unknown): string | null => (typeof v === 'string' && v ? v : typeof v === 'number' ? String(v) : null)
export const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : typeof v === 'string' && v.trim() !== '' && !Number.isNaN(Number(v)) ? Number(v) : null)
export const arr = (v: unknown): Json[] => (Array.isArray(v) ? (v as Json[]) : [])
export const strs = (v: unknown): string[] => arr(v).map(str).filter((s): s is string => !!s)
export const obj = (v: unknown): JsonObj => (isObj(v) ? v : {})
/** `{en, bn, hi}` text or a plain string. */
export const tri = (v: unknown, lang: 'en' | 'bn' | 'hi' = 'en'): string | null => (isObj(v) ? str(v[lang]) : lang === 'en' ? str(v) : null)

/** A short readable rendering of any JSON value (for diffs). */
export function show(v: Json | undefined): string {
  if (v === undefined || v === null || v === '') return '—'
  if (typeof v === 'string') return v
  if (typeof v === 'number' || typeof v === 'boolean') return String(v)
  if (Array.isArray(v)) return v.map((x) => (isObj(x) || Array.isArray(x) ? JSON.stringify(x) : show(x))).join(', ')
  return JSON.stringify(v)
}

/** Flatten an item for a field-by-field diff: top-level fields, with `properties.*` spread out. */
export function flatten(o: JsonObj | null | undefined): Record<string, Json> {
  const out: Record<string, Json> = {}
  for (const [k, v] of Object.entries(o ?? {})) {
    if (k === 'properties' && isObj(v)) for (const [pk, pv] of Object.entries(v)) out[pk] = pv
    else out[k] = v
  }
  return out
}

/* ---------------------------------------------------------------- Kinds */

export type KindMeta = { label: string; plural: string; icon: LucideIcon; color: ModuleKey; hex: string; adoptable: boolean }
/** `hex` defaults to the module colour; kinds that share a module get their own shade so charts stay readable. */
const k = (label: string, plural: string, icon: LucideIcon, color: ModuleKey, adoptable: boolean, hex?: string): KindMeta => ({ label, plural, icon, color, hex: hex ?? moduleTheme[color].hex, adoptable })

export const KINDS: Record<string, KindMeta> = {
  lab_test: k('Lab test', 'Lab tests', FlaskConical, 'reports', true),
  exercise: k('Exercise', 'Exercises', Activity, 'physio', true),
  note_template: k('Note template', 'Note templates', ClipboardList, 'scribe', true),
  exam: k('Examination', 'Examinations', Stethoscope, 'scribe', false, '#0891B2'),
  investigation: k('Investigation', 'Investigations', ScanLine, 'scribe', false, '#0F766E'),
  drug: k('Medicine', 'Medicines', Pill, 'scribe', true, '#0D9488'),
  organism: k('Organism', 'Organisms', Bug, 'infection', true),
  antibiotic: k('Antibiotic', 'Antibiotics', ShieldAlert, 'infection', true, '#C0262D'),
  message_template: k('Message', 'Message templates', MessageSquareText, 'platform', true),
  term: k('Term', 'Dictionary terms', BookA, 'eldercare', false),
}
export const KIND_ORDER = Object.keys(KINDS)
export const kindMeta = (kind: string): KindMeta => KINDS[kind] ?? k(kind.replace(/_/g, ' '), kind.replace(/_/g, ' '), BookOpen, 'platform', false)

/* ---------------------------------------------------------------- Sources */

export type SourceMeta = { short: string; icon: LucideIcon; hex: string; hex2: string; uploads: boolean }
const SOURCES: Record<string, SourceMeta> = {
  loinc: { short: 'LOINC', icon: FlaskConical, hex: '#7A5AC8', hex2: '#B5527A', uploads: true },
  icd11: { short: 'ICD-11', icon: Globe2, hex: '#3B5BDB', hex2: '#4AA3B5', uploads: false },
  icd10: { short: 'ICD-10', icon: FileCode2, hex: '#5B6BD6', hex2: '#7A5AC8', uploads: false },
  snomed_ct: { short: 'SNOMED CT', icon: Network, hex: '#3A7CC0', hex2: '#108A80', uploads: true },
  mesh: { short: 'MeSH', icon: BookA, hex: '#108A80', hex2: '#17A05D', uploads: true },
  who_aware: { short: 'WHO AWaRe', icon: ShieldAlert, hex: '#D92D20', hex2: '#D9822B', uploads: true },
  who_eml: { short: 'WHO EML', icon: Pill, hex: '#17A05D', hex2: '#108A80', uploads: true },
  nlem_india: { short: 'NLEM India', icon: Pill, hex: '#D48806', hex2: '#D9822B', uploads: true },
  ucum: { short: 'UCUM', icon: Ruler, hex: '#64748B', hex2: '#3A7CC0', uploads: false },
  euphoria: { short: 'Euphoria packs', icon: Sparkles, hex: '#3B5BDB', hex2: '#B5527A', uploads: false },
  feed: { short: 'Feed', icon: Rss, hex: '#B5527A', hex2: '#D48806', uploads: false },
  atc: { short: 'ATC', icon: Atom, hex: '#17A05D', hex2: '#3A7CC0', uploads: false },
}
export const sourceMeta = (key: string): SourceMeta =>
  SOURCES[key] ?? (key.startsWith('euphoria') || key.startsWith('pack') ? SOURCES.euphoria : key.includes('feed') ? SOURCES.feed : { short: key.toUpperCase(), icon: LibraryIcon, hex: '#3B5BDB', hex2: '#4AA3B5', uploads: false })
export const sourceItems = (s: Source) => s.items ?? s.item_count ?? 0
export const takesUploads = (s: Source) => s.can_upload ?? s.accepts_upload ?? s.uploads ?? sourceMeta(s.key).uploads
export const canCheck = (s: Source) => s.can_check ?? true
export const pendingReleases = (s: Source) => s.staged ?? s.pending_releases ?? 0
/** A check was asked for and the worker has not run it yet. */
export const checkQueued = (s: Source) => !!s.check_requested_at && (!s.last_checked_at || s.check_requested_at > s.last_checked_at)

export type SourceState = 'up_to_date' | 'update_available' | 'needs_credentials' | 'error' | 'never' | 'off'
export function sourceState(s: Source): SourceState {
  const st = s.status ?? ''
  if (st === 'up_to_date' || st === 'update_available' || st === 'needs_credentials' || st === 'error' || st === 'off' || st === 'never') return st
  if (st === 'ok' || st === 'current') return 'up_to_date'
  if (st === 'failed') return 'error'
  if (s.enabled === false) return 'off'
  if (s.last_error) return 'error'
  if (s.needs_credentials && s.configured !== true) return 'needs_credentials'
  if (pendingReleases(s) > 0) return 'update_available'
  if (!s.last_checked_at && !s.version) return 'never'
  return 'up_to_date'
}
export const SOURCE_STATE: Record<SourceState, { label: string; status: Status; icon: LucideIcon }> = {
  up_to_date: { label: 'Up to date', status: 'good', icon: CheckCircle2 },
  update_available: { label: 'Update available', status: 'watch', icon: RefreshCw },
  needs_credentials: { label: 'Needs credentials', status: 'info', icon: KeyRound },
  error: { label: 'Error', status: 'critical', icon: AlertTriangle },
  never: { label: 'Not checked yet', status: 'neutral', icon: CircleHelp },
  off: { label: 'Off', status: 'neutral', icon: XCircle },
}

/* ---------------------------------------------------------------- Verification, release status, change kinds */

export const VERIFY: Record<string, { label: string; status: Status; icon: LucideIcon }> = {
  verified: { label: 'Verified', status: 'good', icon: CheckCircle2 },
  mismatch: { label: 'Mismatch', status: 'watch', icon: AlertTriangle },
  retired: { label: 'Retired', status: 'critical', icon: XCircle },
  unchecked: { label: 'Unchecked', status: 'neutral', icon: CircleHelp },
}
export const verifyMeta = (v?: string | null) => VERIFY[v ?? 'unchecked'] ?? VERIFY.unchecked

export const RELEASE_STATUS: Record<string, { label: string; status: Status }> = {
  staged: { label: 'Waiting for review', status: 'watch' },
  published: { label: 'Published', status: 'good' },
  rejected: { label: 'Rejected', status: 'critical' },
  superseded: { label: 'Superseded', status: 'neutral' },
  failed: { label: 'Failed', status: 'critical' },
}
export const releaseMeta = (s: string) => RELEASE_STATUS[s] ?? { label: s, status: 'info' as Status }

export const CHANGE: Record<string, { label: string; hex: string; bg: string }> = {
  added: { label: 'Added', hex: '#067647', bg: '#ECFDF3' },
  changed: { label: 'Changed', hex: '#A14A07', bg: '#FEF6E7' },
  retired: { label: 'Retired', hex: '#B42318', bg: '#FEF3F2' },
}
export const changeMeta = (c: string) => CHANGE[c] ?? { label: c, hex: '#475467', bg: '#F3F4F7' }

/** "LOINC 718-7" */
export const refLabel = (r: Ref) => `${sourceMeta(r.system).short} ${r.code}`
