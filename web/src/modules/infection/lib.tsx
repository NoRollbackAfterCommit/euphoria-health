import { AlertTriangle, CheckCircle2, Eye, type LucideIcon } from 'lucide-react'
import { StatusChip, type Status } from '../../components/ui'

export type WardState = 'review_required' | 'watch' | 'routine'
export const wardStateMeta: Record<WardState, { label: string; status: Status; icon: LucideIcon; hex: string; tint: string }> = {
  review_required: { label: 'Review required', status: 'critical', icon: AlertTriangle, hex: '#F43F5E', tint: '#FFE6EA' },
  watch: { label: 'Watch', status: 'watch', icon: Eye, hex: '#F59E0B', tint: '#FFF4DC' },
  routine: { label: 'Routine', status: 'good', icon: CheckCircle2, hex: '#22C55E', tint: '#E3F9EA' },
}
export function WardStateChip({ state }: { state: string }) {
  const m = wardStateMeta[(state as WardState)] ?? wardStateMeta.routine
  return <StatusChip status={m.status} icon={m.icon}>{m.label}</StatusChip>
}

export const bedStateMeta: Record<string, { label: string; hex: string }> = {
  cluster: { label: 'In cluster', hex: '#F43F5E' },
  positive: { label: 'Positive culture', hex: '#FB923C' },
  device: { label: 'Device in place', hex: '#8B5CF6' },
  occupied: { label: 'Occupied', hex: '#38BDF8' },
  empty: { label: 'Empty', hex: '#E1E6F0' },
}

export const flagMeta: Record<string, { label: string; status: Status }> = {
  possible_cluster: { label: 'Possible cluster', status: 'critical' },
  device_candidate: { label: 'Device candidate', status: 'info' },
  watch_organism: { label: 'Watch organism', status: 'watch' },
  none: { label: 'No flag', status: 'neutral' },
}

export const deviceLabel: Record<string, string> = {
  central_line: 'Central line', urinary_catheter: 'Urinary catheter', ventilator: 'Ventilator', other: 'Other device',
}

export const shortDay = (s: string) => new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
export const waitLabel = (m?: number | null) => (m == null ? '—' : m < 60 ? `${m} min` : `${Math.round(m / 60)} h`)
