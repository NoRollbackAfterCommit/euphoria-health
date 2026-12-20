import { AlertTriangle, CheckCircle2, Eye, type LucideIcon } from 'lucide-react'
import { type Status, MetaChip } from '../../components/ui'

export type WardState = 'review_required' | 'watch' | 'routine'
export const wardStateMeta: Record<WardState, { label: string; status: Status; icon: LucideIcon; hex: string; tint: string }> = {
  review_required: { label: 'Review required', status: 'critical', icon: AlertTriangle, hex: '#D92D20', tint: '#FBEFEF' },
  watch: { label: 'Watch', status: 'watch', icon: Eye, hex: '#D48806', tint: '#FBF4EA' },
  routine: { label: 'Routine', status: 'good', icon: CheckCircle2, hex: '#17A05D', tint: '#EEF6F0' },
}
export function WardStateChip({ state }: { state: string }) {
  const m = wardStateMeta[(state as WardState)] ?? wardStateMeta.routine
  return <MetaChip m={m} />
}

export const bedStateMeta: Record<string, { label: string; hex: string }> = {
  cluster: { label: 'In cluster', hex: '#D92D20' },
  positive: { label: 'Positive culture', hex: '#E0904A' },
  device: { label: 'Device in place', hex: '#7A5AC8' },
  occupied: { label: 'Occupied', hex: '#9DB4D3' },
  empty: { label: 'Empty', hex: '#E4E7EC' },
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

export const waitLabel = (m?: number | null) => (m == null ? '—' : m < 60 ? `${m} min` : `${Math.round(m / 60)} h`)
