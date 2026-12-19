/** Shared types and small visual helpers for Lab Reports. */
import {
  AlertTriangle, ArrowDown, ArrowUp, CheckCircle2, CircleDashed, FileWarning, Hourglass, Mail, PauseCircle, ScanLine, Send, Server, FolderOpen, Upload,
  type LucideIcon,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { StatusChip, clsx, type Status } from '../../components/ui'

export const VIOLET = '#8B5CF6'
export const PINK = '#EC4899'

export type Patient = { id: string; name: string; age: number | null; sex: string | null; mrn?: string | null; language?: string | null }
export type ReportStatus = 'reading' | 'needs_check' | 'on_hold' | 'ready' | 'sent' | 'failed'
export type Flag = 'normal' | 'low' | 'high' | 'critical_low' | 'critical_high' | 'unknown'

export type QueueRow = {
  id: string; patient: Patient; panel: string; status: ReportStatus; received_at: string; source: string; source_label: string
  note: string; tests: number; outside: number; unsure: number; language: string; lab_report_no: string
}
export type Intake = { key: string; source: string; label: string; enabled: boolean; last_at: string | null; state: 'connected' | 'watching' | 'error'; message: string | null }
export type Summary = { counts: Partial<Record<ReportStatus, number>>; total_today: number; holds: number; failed_deliveries: number; sent_today: number; intake: Intake[] }

export type Result = {
  id: string; lab_test_id: string | null; code: string | null; test: string; value: string; value_num: number | null; unit: string | null
  range_low: number | null; range_high: number | null; range_text: string; flag: Flag; flag_word: string; needs_check: boolean
  confidence: number | null; page_no: number | null; line: number | null; reason: string | null; corrected: boolean; corrected_by: string | null; read_value: string | null
}
export type ReportDetail = {
  id: string; patient: Patient; panel: string; status: ReportStatus; source: string; source_label: string; received_at: string; collected_at: string
  reported_at: string; lab_report_no: string; page_count: number; pages: { id: string; page_no: number }[]; results: Result[]
  checked_by: string | null; checked_at: string | null; holds: { id: string; result_id: string; status: string }[]
  counts: { total: number; unsure: number; outside: number }
}

export const STATUS: Record<ReportStatus, { label: string; status: Status; icon: LucideIcon; color: string }> = {
  reading: { label: 'Reading', status: 'info', icon: ScanLine, color: '#0EA5E9' },
  needs_check: { label: 'Needs a check', status: 'watch', icon: Hourglass, color: '#F59E0B' },
  on_hold: { label: 'On hold', status: 'critical', icon: PauseCircle, color: '#F43F5E' },
  ready: { label: 'Ready to send', status: 'good', icon: Send, color: '#8B5CF6' },
  sent: { label: 'Sent', status: 'neutral', icon: CheckCircle2, color: '#22C55E' },
  failed: { label: 'Could not open', status: 'critical', icon: FileWarning, color: '#E11D48' },
}

export const SOURCE_ICON: Record<string, LucideIcon> = { api: Server, watched_folder: FolderOpen, email: Mail, upload: Upload, camera: Upload }

export function ReportStatusChip({ status }: { status: ReportStatus }) {
  const s = STATUS[status]
  return <StatusChip status={s.status} icon={s.icon}>{s.label}</StatusChip>
}

export function FlagChip({ flag, children }: { flag: Flag; children?: ReactNode }) {
  const map: Record<Flag, [Status, LucideIcon, string]> = {
    normal: ['good', CheckCircle2, 'In range'], low: ['watch', ArrowDown, 'Below range'], high: ['watch', ArrowUp, 'Above range'],
    critical_low: ['critical', AlertTriangle, 'Critical low'], critical_high: ['critical', AlertTriangle, 'Critical high'], unknown: ['neutral', CircleDashed, 'No range'],
  }
  const [st, icon, label] = map[flag]
  return <StatusChip status={st} icon={icon}>{children ?? label}</StatusChip>
}

export const LANG_LABEL: Record<string, string> = { en: 'English', bn: 'বাংলা', hi: 'हिंदी' }
export const LANG_NAME: Record<string, string> = { en: 'English', bn: 'Bengali', hi: 'Hindi' }

export const who = (p: Patient) => `${p.age ?? ''}${p.sex ? `, ${p.sex[0].toUpperCase()}` : ''}`

/** Horizontal range bar: green band = range on the report, dot = value. */
export function RangeBar({ value, low, high, flag, className }: { value: number | null; low: number | null; high: number | null; flag: Flag; className?: string }) {
  if (value == null) return null
  const lo = low ?? (high != null ? 0 : value * 0.5)
  const hi = high ?? lo * 2 + 1
  const span = hi - lo || 1
  const min = Math.min(lo - span * 0.5, value - span * 0.1)
  const max = Math.max(hi + span * 0.5, value + span * 0.1)
  const pct = (v: number) => ((v - min) / (max - min)) * 100
  const col = flag === 'normal' ? '#22C55E' : flag.startsWith('critical') ? '#F43F5E' : '#F59E0B'
  return (
    <div className={clsx('relative h-2.5 w-full rounded-full bg-[#F1EAFF]', className)}>
      <div className="absolute inset-y-0 rounded-full bg-[#BBF7D0]" style={{ left: `${pct(lo)}%`, width: `${pct(hi) - pct(lo)}%` }} />
      <div className="absolute top-1/2 size-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white shadow" style={{ left: `${pct(value)}%`, background: col }} />
    </div>
  )
}

/** A small coloured fact tile: icon square + label + value. */
export function Fact({ icon: I, label, value, color = VIOLET }: { icon: LucideIcon; label: string; value: ReactNode; color?: string }) {
  return (
    <div className="flex items-center gap-2.5 rounded-2xl bg-mist px-3 py-2.5 min-w-0">
      <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-xl text-white" style={{ background: color }}><I className="size-4.5" /></span>
      <div className="min-w-0 leading-tight"><div className="text-[12px] text-text3">{label}</div><div className="truncate text-[14.5px] font-semibold">{value}</div></div>
    </div>
  )
}

/** Mini segmented count bar, e.g. delivery states. */
export function Segments({ parts }: { parts: { value: number; color: string; label: string }[] }) {
  const total = parts.reduce((a, p) => a + p.value, 0) || 1
  return (
    <div className="flex h-3 w-full overflow-hidden rounded-full bg-line">
      {parts.filter((p) => p.value > 0).map((p) => <div key={p.label} title={`${p.label}: ${p.value}`} style={{ width: `${(p.value / total) * 100}%`, background: p.color }} />)}
    </div>
  )
}

export const shortDate = (s: string) => new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: '2-digit' })
