import { AlertTriangle, CalendarX2, CheckCircle2, ListTodo, Sparkles, TrendingDown, type LucideIcon } from 'lucide-react'
import type { Status } from '../../components/ui'

type Seg = [number, number, number, number]
type Pose = { head: [number, number]; body: Seg[]; move: Seg[]; arc?: [number, number, number, number, number]; ground?: number; chair?: boolean; bed?: boolean }

// Simple line figures, drawn in a 120×120 box. Green segments are the moving part.
const POSES: Record<string, Pose> = {
  knee_bend: { head: [44, 22], chair: true, ground: 108, body: [[44, 30, 46, 64], [46, 64, 72, 66], [46, 40, 60, 54]], move: [[72, 66, 92, 92]], arc: [72, 66, 18, 0, 50] },
  leg_raise: { head: [18, 80], bed: true, ground: 98, body: [[26, 82, 62, 84], [62, 84, 100, 86], [34, 82, 44, 90]], move: [[62, 84, 98, 56]], arc: [62, 84, 22, -40, 0] },
  heel_slide: { head: [18, 80], bed: true, ground: 98, body: [[26, 82, 62, 84], [62, 84, 100, 86]], move: [[62, 84, 80, 62], [80, 62, 96, 86]], arc: [62, 84, 18, -50, 0] },
  arm_forward: { head: [60, 18], ground: 112, body: [[60, 26, 60, 66], [60, 66, 52, 108], [60, 66, 68, 108], [60, 34, 54, 60]], move: [[60, 34, 90, 14]], arc: [60, 34, 20, -35, 90] },
  arm_side: { head: [60, 18], ground: 112, body: [[60, 26, 60, 66], [60, 66, 50, 108], [60, 66, 70, 108]], move: [[60, 34, 96, 22], [60, 34, 24, 22]], arc: [60, 34, 22, -20, 90] },
  sit_stand: { head: [52, 26], chair: true, ground: 108, body: [[52, 34, 50, 64], [50, 34, 66, 48]], move: [[50, 64, 74, 76], [74, 76, 72, 106]], arc: [50, 64, 16, 10, 60] },
  hip_lift: { head: [16, 70], ground: 98, body: [[24, 74, 62, 84], [62, 84, 100, 90], [30, 76, 40, 94]], move: [[62, 84, 98, 60]], arc: [62, 84, 20, -35, 5] },
  ankle_pump: { head: [16, 76], bed: true, ground: 98, body: [[24, 80, 60, 84], [60, 84, 92, 86]], move: [[92, 86, 100, 70]], arc: [92, 86, 12, -80, -10] },
  elbow_bend: { head: [60, 18], ground: 112, body: [[60, 26, 60, 66], [60, 66, 52, 108], [60, 66, 68, 108], [60, 34, 76, 58]], move: [[76, 58, 80, 34]], arc: [76, 58, 12, -90, -20] },
  generic: { head: [60, 18], ground: 112, body: [[60, 26, 60, 66], [60, 66, 52, 108], [60, 66, 68, 108], [60, 34, 46, 58]], move: [[60, 34, 80, 54]] },
}

function arcPath(cx: number, cy: number, r: number, a0: number, a1: number) {
  const p = (a: number) => [cx + r * Math.cos((a * Math.PI) / 180), cy + r * Math.sin((a * Math.PI) / 180)]
  const [x0, y0] = p(a0), [x1, y1] = p(a1)
  return `M${x0.toFixed(1)},${y0.toFixed(1)} A${r},${r} 0 0 1 ${x1.toFixed(1)},${y1.toFixed(1)}`
}

export function ExerciseFigure({ drawing, size = 120, color = '#22C55E', bg = true }: { drawing?: string | null; size?: number; color?: string; bg?: boolean }) {
  const p = POSES[drawing ?? 'generic'] ?? POSES.generic
  return (
    <svg viewBox="0 0 120 120" width={size} height={size} aria-hidden className="shrink-0">
      {bg && <rect x="0" y="0" width="120" height="120" rx="22" fill="#E3F9EA" />}
      {p.ground && <line x1="8" x2="112" y1={p.ground + 4} y2={p.ground + 4} stroke="#BFE8CD" strokeWidth="3" strokeLinecap="round" />}
      {p.chair && <path d="M30 66 H66 M34 66 V108 M62 66 V108 M30 66 V34" stroke="#9AD9B0" strokeWidth="4" fill="none" strokeLinecap="round" />}
      {p.bed && <rect x="8" y="90" width="104" height="8" rx="4" fill="#BFE8CD" />}
      {p.arc && <path d={arcPath(...p.arc)} stroke="#F59E0B" strokeWidth="3" fill="none" strokeDasharray="4 4" strokeLinecap="round" />}
      {p.body.map((s, i) => <line key={i} x1={s[0]} y1={s[1]} x2={s[2]} y2={s[3]} stroke="#0E1633" strokeWidth="6" strokeLinecap="round" />)}
      {p.move.map((s, i) => <line key={`m${i}`} x1={s[0]} y1={s[1]} x2={s[2]} y2={s[3]} stroke={color} strokeWidth="7" strokeLinecap="round" />)}
      <circle cx={p.head[0]} cy={p.head[1]} r="9" fill="#0E1633" />
    </svg>
  )
}

export const flagMeta: Record<string, { label: string; status: Status; icon: LucideIcon; hex: string }> = {
  high_pain: { label: 'High pain', status: 'critical', icon: AlertTriangle, hex: '#F43F5E' },
  range_drop: { label: 'Drop in range', status: 'watch', icon: TrendingDown, hex: '#F59E0B' },
  missed_sessions: { label: 'Missed sessions', status: 'watch', icon: CalendarX2, hex: '#8B5CF6' },
  no_sessions: { label: 'No sessions yet', status: 'info', icon: Sparkles, hex: '#0EA5E9' },
  on_track: { label: 'On programme', status: 'good', icon: CheckCircle2, hex: '#22C55E' },
}

export const taskMeta = (k?: string | null) => flagMeta[k ?? ''] ?? { label: 'Task', status: 'info' as Status, icon: ListTodo, hex: '#0EA5E9' }

export const dayStateMeta: Record<string, { label: string; hex: string; text?: string }> = {
  done: { label: 'Done', hex: '#22C55E' },
  partial: { label: 'Ended early', hex: '#A3E635' },
  high_pain: { label: 'High pain', hex: '#F43F5E' },
  missed: { label: 'Missed', hex: '#FDE68A', text: '#8f5400' },
  today: { label: 'Today, not done yet', hex: '#E0F4FE', text: '#0369a1' },
  rest: { label: 'Rest day', hex: '#F3F5FA' },
  before: { label: 'Before start', hex: '#ffffff' },
  future: { label: 'Coming', hex: '#ffffff' },
}

export const painColor = (p?: number | null) => (p == null ? '#C9D1E3' : p >= 7 ? '#F43F5E' : p >= 4 ? '#F59E0B' : '#22C55E')
export const dayShort = (s: string) => new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
export const sideLabel: Record<string, string> = { left: 'Left', right: 'Right', both: 'Both' }
