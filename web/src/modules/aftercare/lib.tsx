/** Aftercare shared types, colours and small visuals (waveform, answer pills, call-day timeline). */
import {
  Activity, Baby, Bone, CheckCircle2, CircleHelp, Droplets, HeartPulse, Hourglass, Languages, MessageCircle, Pause, PhoneCall,
  PhoneMissed, PhoneOff, Play, RotateCcw, Scissors, Siren, Stethoscope, Wind, type LucideIcon,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useResetOn } from '../../lib/hooks'
import { clsx, IconBubble, type Status, MetaChip, statusTone } from '../../components/ui'
import { LANG_LABEL, mmss } from '../../lib/format'
import type { Patient } from '../../lib/types'

export type { Patient }
export type QueueItem = {
  task_id: string; kind: string; priority: string; title: string; detail: string | null; status: string; created_at: string
  closed_at: string | null; closed_by: string | null; outcome: string | null; waiting_min: number; patient: Patient
  call: { id: string; day: number; due_at: string; channel: string; status: string }; enrolment_id: string; language: string
  condition: string; heard: string | null; heard_en: string | null
}
type Answer = {
  id: string; question_id: string; position: number; key: string; text_en: string; text_bn: string | null; text_hi: string | null
  matched_key: string | null; matched_label: string | null; matched_label_bn: string | null; is_unclear: boolean; is_red_flag: boolean
  confidence: number | null; heard: string | null; heard_en: string | null; at_s: number
}
export type CallDetail = {
  id: string; day: number; due_at: string; channel: string; status: string; duration_s: number | null; recording_uri: string | null
  started_at: string; answers: Answer[]
  attempts: { id: string; started_at: string; ended_at: string | null; result: string | null; duration_s: number | null }[]
}

export const PINK = '#B5527A'

export const KIND: Record<string, { label: string; icon: LucideIcon; status: Status; hex: string; tint: string }> = {
  red_flag: { label: 'Red flag', icon: Siren, status: 'critical', hex: '#D92D20', tint: '#FBEFEF' },
  unclear_reply: { label: 'Unclear reply', icon: CircleHelp, status: 'watch', hex: '#D48806', tint: '#FBF4EA' },
  routine: { label: 'Routine', icon: PhoneCall, status: 'info', hex: '#3A7CC0', tint: '#EEF4FA' },
  hand_over: { label: 'Duty doctor', icon: Stethoscope, status: 'critical', hex: '#7A5AC8', tint: '#F3F0FA' },
}

export function KindChip({ kind }: { kind: string }) {
  const k = KIND[kind] ?? KIND.routine
  return <MetaChip m={k} />
}

const CONDITION_ICON: Record<string, LucideIcon> = {
  'Heart bypass surgery': HeartPulse, 'Heart failure': HeartPulse, 'Knee replacement': Bone, 'Hip fracture surgery': Bone,
  'Caesarean delivery': Baby, 'Gallbladder surgery': Scissors, Pneumonia: Wind, 'Any other discharge': Activity,
}
/** The icon for a patient's condition (falls back to a drop). */
export function ConditionIcon({ condition, className }: { condition?: string | null; className?: string }) {
  const I = (condition && CONDITION_ICON[condition]) || Droplets
  return <I className={className} />
}

export function LangChip({ lang }: { lang: string }) {
  return (
    <span className="inline-flex h-6 items-center gap-1 rounded-md bg-[#F3F0FA] px-2 text-[12px] font-semibold text-[#5E43A3]">
      <Languages className="size-3.5" />{LANG_LABEL[lang] ?? lang}
    </span>
  )
}

export function waiting(min: number) {
  if (min < 60) return `${min} min`
  const h = Math.floor(min / 60)
  return h < 24 ? `${h} h` : `${Math.floor(h / 24)} d`
}


/** A reply shown as a coloured pill: red flag, unclear, or the matched answer. */
export function AnswerPill({ a, lang = 'en' }: { a: Pick<Answer, 'is_red_flag' | 'is_unclear' | 'matched_label' | 'matched_label_bn' | 'matched_key'>; lang?: string }) {
  if (a.is_red_flag) return <span className={clsx('inline-flex h-7 items-center gap-1.5 rounded-md border px-2 text-[12.5px] font-semibold', statusTone.critical)}><Siren className="size-3.5" />{a.matched_label ?? 'Yes'} · red flag</span>
  if (a.is_unclear) return <span className="inline-flex h-7 items-center gap-1.5 rounded-md bg-watch-bg px-2 text-[12.5px] font-semibold text-watch"><CircleHelp className="size-3.5" />Unclear</span>
  const label = lang === 'bn' ? a.matched_label_bn ?? a.matched_label : a.matched_label
  const good = ['no', 'yes_all', 'yes'].includes(a.matched_key ?? '')
  return (
    <span className={clsx('inline-flex h-7 items-center gap-1.5 rounded-md px-2 text-[12.5px] font-semibold', good ? 'bg-good-bg text-good' : 'bg-info-bg text-info')}>
      <CheckCircle2 className="size-3.5" />{label ?? '—'}
    </span>
  )
}

/** Short question label: the key in plain words with an icon tile, used in answer grids. */
const Q_LABEL: Record<string, string> = {
  fever: 'Fever', breath: 'Breathless', wound: 'Wound', calf: 'Calf pain', walk: 'Walking', meds: 'Medicines', visit: 'Visit',
  weight: 'Weight', bleeding: 'Bleeding', pain: 'Pain', cough: 'Cough', feeding: 'Feeding',
}
const qLabel = (k: string) => Q_LABEL[k] ?? k

export function AnswerGrid({ answers, selected, onSelect }: { answers: Answer[]; selected?: string | null; onSelect?: (a: Answer) => void }) {
  return (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
      {answers.map((a) => {
        const tone = a.is_red_flag ? '#D92D20' : a.is_unclear ? '#D48806' : '#17A05D'
        const Icon = a.is_red_flag ? Siren : a.is_unclear ? CircleHelp : CheckCircle2
        return (
          <button key={a.id} type="button" onClick={() => onSelect?.(a)} title={a.text_en}
            className={clsx('flex items-center gap-2 rounded-lg border px-2.5 py-2 text-left transition', onSelect && 'cursor-pointer hover:shadow-sm',
              selected === a.id ? 'ring-2 ring-offset-1' : 'border-line')}
            style={{ background: `${tone}12`, borderColor: `${tone}55`, ...(selected === a.id ? { boxShadow: `0 0 0 2px ${tone}` } : {}) }}>
            <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-lg border border-line bg-white" style={{ color: tone }}><Icon className="size-4" /></span>
            <span className="min-w-0">
              <span className="block text-[12px] text-text3">{qLabel(a.key)}</span>
              <span className="block truncate text-[13.5px] font-semibold">{a.is_unclear ? 'Unclear' : a.matched_label}</span>
            </span>
          </button>
        )
      })}
    </div>
  )
}

/** Drawn audio waveform with a play head. No audio is fetched in the demo; play animates the head. */
export function Waveform({ duration, markers = [], seed = 'x', height = 56, color = PINK, startAt, compact }: {
  duration: number; markers?: { at: number; color: string; label?: string }[]; seed?: string; height?: number; color?: string; startAt?: number; compact?: boolean
}) {
  const [pos, setPos] = useState(startAt ?? 0)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  useResetOn([startAt], () => { if (startAt != null) { setPos(startAt); setPlaying(true) } })
  useEffect(() => {
    if (!playing) return
    const t = setInterval(() => setPos((p) => (p + 0.25 * speed >= duration ? (setPlaying(false), duration) : p + 0.25 * speed)), 250)
    return () => clearInterval(t)
  }, [playing, speed, duration])
  const bars = useMemo(() => {
    let h = [...seed].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7)
    return Array.from({ length: compact ? 48 : 90 }, () => { h = (h * 1103515245 + 12345) >>> 0; return 0.18 + ((h >>> 8) % 1000) / 1250 })
  }, [seed, compact])
  const pct = duration ? pos / duration : 0
  return (
    <div className="flex items-center gap-3">
      <button type="button" onClick={() => setPlaying((p) => !p)} aria-label={playing ? 'Pause' : 'Play'}
        className="inline-flex size-9 shrink-0 cursor-pointer items-center justify-center rounded-full text-white transition-opacity hover:opacity-90" style={{ background: color }}>
        {playing ? <Pause className="size-4" /> : <Play className="size-4 translate-x-px" />}
      </button>
      <div className="relative flex-1 cursor-pointer" style={{ height }} onClick={(e) => {
        const r = e.currentTarget.getBoundingClientRect(); setPos(((e.clientX - r.left) / r.width) * duration)
      }}>
        <div className="absolute inset-0 flex items-center gap-[2px]">
          {bars.map((b, i) => (
            <span key={i} className="flex-1 rounded-full" style={{ height: `${b * 100}%`, background: i / bars.length <= pct ? color : '#E4E7EC' }} />
          ))}
        </div>
        {markers.map((m, i) => (
          <span key={i} title={m.label} className="absolute -top-1 bottom-[-4px] w-[3px] rounded-full" style={{ left: `${(m.at / duration) * 100}%`, background: m.color }}>
            <span className="absolute -top-1.5 left-1/2 size-2.5 -translate-x-1/2 rounded-full" style={{ background: m.color }} />
          </span>
        ))}
      </div>
      <span className="w-[86px] shrink-0 text-right text-[12.5px] tabular-nums text-text2">{mmss(pos)} / {mmss(duration)}</span>
      {!compact && (
        <button type="button" onClick={() => setSpeed((s) => (s === 1 ? 1.5 : s === 1.5 ? 2 : 1))}
          className="h-8 w-12 shrink-0 cursor-pointer rounded-lg border border-line text-[12.5px] font-semibold text-text2 hover:bg-mist">{speed}x</button>
      )}
    </div>
  )
}

/** Day 1 / 3 / 7 dots coloured by call state. */
export const CALL_STATE: Record<string, { label: string; status: Status; icon: LucideIcon; hex: string }> = {
  reached: { label: 'Reached', status: 'good', icon: CheckCircle2, hex: '#17A05D' },
  scheduled: { label: 'Scheduled', status: 'neutral', icon: Hourglass, hex: '#94A3B8' },
  to_call: { label: 'Still to call', status: 'neutral', icon: Hourglass, hex: '#94A3B8' },
  on_call: { label: 'On the call now', status: 'info', icon: PhoneCall, hex: '#3B5BDB' },
  retry: { label: 'Retry set', status: 'watch', icon: RotateCcw, hex: '#D48806' },
  no_answer: { label: 'No answer', status: 'critical', icon: PhoneMissed, hex: '#D92D20' },
  failed: { label: 'Not reached', status: 'critical', icon: PhoneOff, hex: '#D92D20' },
  moved_to_whatsapp: { label: 'Moved to WhatsApp', status: 'good', icon: MessageCircle, hex: '#10B981' },
  cancelled: { label: 'Paused', status: 'neutral', icon: Pause, hex: '#94A3B8' },
}
export function CallStateChip({ state }: { state: string }) {
  const s = CALL_STATE[state] ?? CALL_STATE.scheduled
  return <MetaChip m={s} />
}

export function DayDots({ calls }: { calls: { day: number; status: string; flag?: boolean }[] }) {
  return (
    <div className="flex items-center">
      {calls.map((c, i) => {
        const s = CALL_STATE[c.status] ?? CALL_STATE.scheduled
        return (
          <div key={c.day} className="flex items-center">
            {i > 0 && <span className="h-0.5 w-5 bg-line" />}
            <span title={`Day ${c.day}: ${c.flag ? 'red flag' : s.label}`} className={clsx('inline-flex size-7 items-center justify-center rounded-full border text-[11.5px] font-semibold', statusTone[c.flag ? 'critical' : s.status])}>{c.flag ? <Siren className="size-3.5" /> : `D${c.day}`}</span>
          </div>
        )
      })}
    </div>
  )
}

/** A soft pink speech bubble for what the patient said, with the English line under it. */
export function HeardBubble({ heard, en, tone = PINK }: { heard: string | null; en?: string | null; tone?: string }) {
  if (!heard) return null
  return (
    <div className="rounded-lg rounded-tl-md px-4 py-3" style={{ background: `${tone}14`, border: `1px solid ${tone}40` }}>
      <div className="text-[16px] font-semibold leading-6">{heard}</div>
      {en && <div className="mt-0.5 text-[13.5px] text-text2">“{en}”</div>}
    </div>
  )
}

/** Icon + label + value tile for the patient facts strip (`boxed` = outlined instead of filled). */
export function Fact({ icon, label, value, boxed }: { icon: LucideIcon; label: string; value: string; boxed?: boolean }) {
  return (
    <div className={clsx('flex items-center gap-2.5 rounded-lg px-3 py-2', boxed ? 'border border-line' : 'bg-mist')}>
      <IconBubble icon={icon} color="aftercare" size="sm" />
      <div className="min-w-0"><div className="text-[12px] text-text3">{label}</div><div className="truncate text-[13.5px] font-semibold">{value}</div></div>
    </div>
  )
}

/** Big tap-to-pick option tile (icon above label), filled with `hex` when chosen. */
export function Choice({ on, onClick, icon: Icon, label, hex }: { on: boolean; onClick: () => void; icon: LucideIcon; label: string; hex: string }) {
  return (
    <button type="button" onClick={onClick}
      aria-pressed={on} className={clsx('flex cursor-pointer flex-col items-center gap-1.5 rounded-lg border px-2 py-3 text-center text-[13px] font-medium transition-colors', on ? 'border-cobalt bg-cobalt-tint text-cobalt-text ring-[3px] ring-cobalt/15' : 'border-line bg-white hover:border-strong-line')}>
      <span className="inline-flex size-8 items-center justify-center rounded-lg" style={{ background: `${hex}14`, color: hex }}><Icon className="size-[18px]" /></span>
      {label}
    </button>
  )
}
