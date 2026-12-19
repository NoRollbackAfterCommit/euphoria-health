import {
  Bug, Cpu, FlaskConical, HeartHandshake, House, LayoutGrid, Mic, PersonStanding, ReceiptIndianRupee, type LucideIcon,
} from 'lucide-react'
import { StatusChip, type Status } from '../../components/ui'
import { moduleTheme } from '../theme'
import type { ModuleKey } from '../types'

export const moduleIcon: Record<ModuleKey, LucideIcon> = {
  platform: LayoutGrid, reports: FlaskConical, claims: ReceiptIndianRupee, aftercare: HeartHandshake,
  scribe: Mic, infection: Bug, physio: PersonStanding, eldercare: House,
}
export const moduleName: Record<ModuleKey, string> = {
  platform: 'Platform', reports: 'Lab Reports', claims: 'Claims', aftercare: 'Aftercare', scribe: 'Scribe',
  infection: 'Infection Watch', physio: 'Physio', eldercare: 'Elder Care',
}
export const moduleBase = (m: string) => (m === 'platform' ? '/' : `/${m}`)
export const asModule = (m: string): ModuleKey => (m in moduleTheme ? (m as ModuleKey) : 'platform')

export type Task = {
  id: string; module: ModuleKey; module_name: string; kind: string; title: string; detail: string | null
  priority: 'urgent' | 'high' | 'normal'; status: string; created_at: string; closed_at: string | null; outcome: string | null
  waiting_minutes: number; waiting_label: string; wait_status: Status
  patient: string | null; mrn: string | null; place: string | null; bed: string | null
  assigned_to: string | null; assigned_role: string | null; mine: boolean; next_step: string; subject_table: string | null
}
export type Counts = { all: number; mine: number; role: number; urgent: number }

export type Engine = {
  id: string; key: string; name: string; model_name: string | null; model_version: string | null; runs_on: string; tier: number
  status: 'ready' | 'busy' | 'down'; last_restart_at: string | null; queue: number; done_today: number; failed_today: number
  avg_seconds?: number | null; recent?: { hour: string; n: number }[]
}

export const engineIcon = (_key: string) => Cpu

/** A coloured, square module icon. */
export function ModuleIcon({ module, size = 40, solid = true }: { module: string; size?: number; solid?: boolean }) {
  const k = asModule(module)
  const t = moduleTheme[k]
  const I = moduleIcon[k]
  return (
    <span className="inline-flex shrink-0 items-center justify-center rounded-xl" title={moduleName[k]}
      style={{ width: size, height: size, background: solid ? `linear-gradient(135deg, ${t.hex}, ${t.hex2})` : t.tint, color: solid ? '#fff' : t.hex }}>
      <I style={{ width: size * 0.5, height: size * 0.5 }} strokeWidth={2} />
    </span>
  )
}

export function WaitChip({ t }: { t: Pick<Task, 'wait_status' | 'waiting_label' | 'priority'> }) {
  const word = t.wait_status === 'critical' ? 'Critical' : t.wait_status === 'watch' ? 'Watch' : 'Waiting'
  return <StatusChip status={t.wait_status}>{word} · {t.waiting_label}</StatusChip>
}

export function EngineChip({ status, queue }: { status: Engine['status']; queue?: number }) {
  if (status === 'busy') return <StatusChip status="watch">Busy{queue ? ` · ${queue} waiting` : ''}</StatusChip>
  if (status === 'down') return <StatusChip status="critical">Down</StatusChip>
  return <StatusChip status="good">Ready</StatusChip>
}

export const where = (r: string) => ({ server: 'Hospital server', desktop: 'Desktop', phone: 'On the phone', edge_box: 'Home box' }[r] ?? r)

/** A small row of coloured dots: one per run, oldest first. */
export function RunDots({ runs }: { runs: { status: string }[] }) {
  return (
    <span className="inline-flex items-center gap-1">
      {runs.map((r, i) => (
        <span key={i} title={r.status} className="h-4 w-1.5 rounded-full"
          style={{ background: r.status === 'failed' ? '#F43F5E' : r.status === 'running' ? '#F59E0B' : '#22C55E' }} />
      ))}
    </span>
  )
}

export function Segment<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: { value: T; label: string }[] }) {
  return (
    <div className="inline-flex rounded-xl bg-mist p-1">
      {items.map((it) => (
        <button key={it.value} type="button" onClick={() => onChange(it.value)}
          className={`h-8 rounded-lg px-3 text-[13px] font-semibold cursor-pointer transition ${value === it.value ? 'bg-white text-midnight shadow-sm' : 'text-text2 hover:text-midnight'}`}>
          {it.label}
        </button>
      ))}
    </div>
  )
}

export const roleLabel = (k: string) => k.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())
