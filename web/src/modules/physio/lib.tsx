import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, CalendarX2, Check, CheckCircle2, Download, ListTodo, Share2, Sparkles, TrendingDown, type LucideIcon } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { Status } from '../../components/ui'
import { api } from '../../lib/api'
import { onFrame, poseAt, type Figure } from './figure'
import { FIGURES } from './figures.gen'

/** Which drawing a key names: a library figure, or a recorded exercise ("rec:<exercise id>", fetched from the API). */
export const recordedId = (drawing?: string | null) => (drawing?.startsWith('rec:') ? drawing.slice(4) : null)

/** An absolute link to an API path such as a GIF (for <a href>, <img src> and sharing). */
export const apiUrl = (path: string) => `${(import.meta.env.VITE_API_URL as string | undefined) ?? ''}${path}`

/** The animated GIF of a library figure (public: a stick drawing only). */
export const libraryGifUrl = (drawing?: string | null) => apiUrl(`/api/library/figures/${drawing && FIGURES[drawing] ? drawing : 'generic'}.gif`)

function arcPath(cx: number, cy: number, r: number, a0: number, a1: number) {
  const p = (a: number) => [cx + r * Math.cos((a * Math.PI) / 180), cy + r * Math.sin((a * Math.PI) / 180)]
  const [x0, y0] = p(a0), [x1, y1] = p(a1)
  return `M${x0.toFixed(1)},${y0.toFixed(1)} A${r},${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1.toFixed(1)},${y1.toFixed(1)}`
}

const reducedMotion = () => typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

/**
 * Exercise line figure (120×120 box; green = the moving part). Animated by default where it is shown large (64 px and
 * up): the movement plays start → end → start in a loop, click to pause. Still when the user prefers reduced motion.
 * Library figures: figures.gen.ts (from backend/library/figures.json, the same file the phone app and the GIF use).
 */
export function ExerciseFigure({ drawing, size = 120, color = '#22C55E', bg = true, animate, figure }: {
  drawing?: string | null; size?: number; color?: string; bg?: boolean; animate?: boolean; figure?: Figure | null
}) {
  const rec = recordedId(drawing)
  const fetched = useQuery({
    queryKey: ['physio', 'figure', rec], enabled: !!rec && !figure, staleTime: 10 * 60_000,
    queryFn: () => api<{ figure: Figure }>(`/physio/exercises/${rec}/figure`),
  })
  const fig = figure ?? (rec ? fetched.data?.figure : null) ?? FIGURES[drawing ?? 'generic'] ?? FIGURES.generic
  const wanted = (animate ?? size >= 64) && !reducedMotion()
  const [paused, setPaused] = useState(false)
  const [t, setT] = useState(0)
  const tRef = useRef(0)
  const ref = useRef<SVGSVGElement>(null)
  const [visible, setVisible] = useState(true)
  useEffect(() => {
    const el = ref.current
    if (!wanted || !el || typeof IntersectionObserver === 'undefined') return
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting))
    io.observe(el)
    return () => io.disconnect()
  }, [wanted])
  const playing = wanted && !paused && visible
  useEffect(() => {
    if (!playing) return
    let origin = -1
    // Resume where a pause stopped.
    return onFrame((now) => {
      if (origin < 0) origin = now - tRef.current * 1000
      tRef.current = (now - origin) / 1000
      setT(tRef.current)
    })
    // t is only read when playing starts, so a pause resumes where it stopped.
  }, [playing, fig])
  const p = wanted ? poseAt(fig, t) : fig.frames[0]
  const sc = fig.scene
  const line = (s: number[], key: string, stroke: string, w: number) => <line key={key} x1={s[0]} y1={s[1]} x2={s[2]} y2={s[3]} stroke={stroke} strokeWidth={w} strokeLinecap="round" />
  return (
    <svg ref={ref} viewBox="0 0 120 120" width={size} height={size} className={wanted ? 'shrink-0 cursor-pointer' : 'shrink-0'}
      role={wanted ? 'button' : undefined} aria-hidden={wanted ? undefined : true} aria-label={wanted ? (paused ? 'Play the movement' : 'Pause the movement') : undefined}
      onClick={wanted ? (ev) => { ev.stopPropagation(); setPaused(!paused) } : undefined}>
      {wanted && <title>{paused ? 'Click to play' : 'Click to pause'}</title>}
      {bg && <rect x="0" y="0" width="120" height="120" rx="22" fill="#E3F9EA" />}
      {sc.ground != null && <line x1="8" x2="112" y1={sc.ground + 4} y2={sc.ground + 4} stroke="#BFE8CD" strokeWidth="3" strokeLinecap="round" />}
      {sc.chair && <path d="M30 66 H66 M34 66 V108 M62 66 V108 M30 66 V34" stroke="#9AD9B0" strokeWidth="4" fill="none" strokeLinecap="round" />}
      {sc.bed && <rect x="8" y="90" width="104" height="8" rx="4" fill="#BFE8CD" />}
      {sc.box && <rect x={sc.box[0]} y={sc.box[1]} width={sc.box[2]} height={sc.box[3]} rx="3" fill="#BFE8CD" />}
      {sc.arc && <path d={arcPath(sc.arc[0], sc.arc[1], sc.arc[2], sc.arc[3], sc.arc[4])} stroke="#F59E0B" strokeWidth="3" fill="none" strokeDasharray="4 4" strokeLinecap="round" />}
      {p.prop.map((s, i) => line(s, `p${i}`, '#F59E0B', 2.5))}
      {p.body.map((s, i) => line(s, `b${i}`, '#0E1633', 6))}
      {p.move.map((s, i) => line(s, `m${i}`, color, 7))}
      {p.ball && <circle cx={p.ball[0]} cy={p.ball[1]} r={p.ball[2]} fill="#F59E0B" />}
      <circle cx={p.head[0]} cy={p.head[1]} r="9" fill="#0E1633" />
      {p.face && <circle cx={p.head[0] + p.face[0]} cy={p.head[1] + p.face[1]} r="2.5" fill="#fff" />}
      {wanted && paused && <g><circle cx="106" cy="14" r="9" fill="#0E1633" opacity=".75" /><path d="M103 9.5 L111 14 L103 18.5 Z" fill="#fff" /></g>}
    </svg>
  )
}

/** "GIF" and "Copy link" buttons for sending the animation to a patient (WhatsApp) or printing it. */
export function FigureShare({ url, name }: { url: string; name: string }) {
  const [copied, setCopied] = useState(false)
  const abs = url.startsWith('http') ? url : new URL(apiUrl(url), location.origin).toString()
  return (
    <div className="flex flex-wrap gap-2">
      <a href={abs} download={`${name.replace(/[^\w]+/g, '-').toLowerCase()}.gif`} target="_blank" rel="noreferrer"
        className="inline-flex items-center gap-1.5 rounded-xl bg-physio-500 px-3 py-1.5 text-[13px] font-semibold text-white hover:bg-physio-700">
        <Download className="size-4" />Download GIF
      </a>
      <button type="button" onClick={() => { navigator.clipboard?.writeText(abs).then(() => setCopied(true)) }}
        className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-physio-100 px-3 py-1.5 text-[13px] font-semibold text-physio-700 hover:bg-physio-500/20">
        {copied ? <Check className="size-4" /> : <Share2 className="size-4" />}{copied ? 'Link copied' : 'Copy link to share'}
      </button>
    </div>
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
