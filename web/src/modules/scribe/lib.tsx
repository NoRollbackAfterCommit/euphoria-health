/** Scribe shared types, state colours and visuals (live waveform, transcript bubbles, step header). */
import { CheckCircle2, CircleDot, FileWarning, Hourglass, Mic, PenLine, Send, Stethoscope, type LucideIcon } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { clsx, Steps, type Status, MetaChip } from '../../components/ui'
import { tokenStore } from '../../lib/api'
import type { Patient } from '../../lib/types'

export type { Patient }
export type Part = { text: string; unclear: boolean }
export type Segment = { id: string; seq: number; speaker: 'doctor' | 'patient' | 'other'; language: string | null; start_ms: number; at: string; text: string; parts: Part[]; unclear: boolean }
export type Line = { id: string; text: string; origin: string; edited: boolean; sources: string[]; check: boolean; source_label: string | null; source_ms: number | null }
export type Section = { key: string; title: string; required: boolean; lines: Line[] }

export const STATE: Record<string, { label: string; status: Status; icon: LucideIcon; hex: string; tint: string }> = {
  not_started: { label: 'Not started', status: 'neutral', icon: Hourglass, hex: '#94A3B8', tint: '#F1F5F9' },
  recording: { label: 'Recording', status: 'info', icon: Mic, hex: '#3A7CC0', tint: '#EEF4FA' },
  transcribing: { label: 'Transcribing', status: 'info', icon: CircleDot, hex: '#3A7CC0', tint: '#EEF4FA' },
  needs_check: { label: 'Needs your check', status: 'watch', icon: PenLine, hex: '#D48806', tint: '#FBF4EA' },
  draft_ready: { label: 'Draft ready', status: 'info', icon: Stethoscope, hex: '#7A5AC8', tint: '#F3F0FA' },
  signed: { label: 'Signed', status: 'good', icon: CheckCircle2, hex: '#108A80', tint: '#EBF6F5' },
  signed_not_sent: { label: 'Signed, not sent', status: 'critical', icon: FileWarning, hex: '#D92D20', tint: '#FBEFEF' },
  sent: { label: 'Sent', status: 'good', icon: Send, hex: '#108A80', tint: '#EBF6F5' },
}
export function StateChip({ state }: { state: string }) {
  const s = STATE[state] ?? STATE.not_started
  return <MetaChip m={s} />
}

export const LANG_LABEL: Record<string, string> = { bn: 'বাংলা', hi: 'हिंदी', en: 'EN' }
/** Medicine form colours (formulary and prescription). */
export const FORM_HEX: Record<string, string> = { tablet: '#108A80', syrup: '#B5527A', capsule: '#7A5AC8', gel: '#D48806', inhaler: '#3A7CC0', injection: '#D92D20', sachet: '#17A05D', drops: '#5B6BD6', cream: '#D9822B' }
const LANG_HEX: Record<string, string> = { bn: '#B5527A', hi: '#D48806', en: '#3B5BDB' }
export function Lang({ l }: { l: string | null }) {
  if (!l) return null
  return <span className="inline-flex h-5 items-center rounded-md px-1.5 text-[11px] font-semibold text-white" style={{ background: LANG_HEX[l] ?? '#94A3B8' }}>{LANG_LABEL[l] ?? l}</span>
}

export const clock = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`

/** Text with unclear words underlined (wavy amber). */
export function Spoken({ parts, className }: { parts: Part[]; className?: string }) {
  return (
    <span className={className}>
      {parts.map((p, i) => p.unclear
        ? <span key={i} className="rounded bg-watch-bg px-0.5 underline decoration-[#D48806] decoration-wavy decoration-2 underline-offset-4" title="Not heard clearly">{p.text}</span>
        : <span key={i}>{p.text}</span>)}
    </span>
  )
}

/** One transcript bubble: patient on the left, doctor on the right. */
export function Bubble({ s, boxed, onClick, dark }: { s: Segment; boxed?: boolean; onClick?: () => void; dark?: boolean }) {
  const doc = s.speaker === 'doctor'
  return (
    <div className={clsx('flex', doc ? 'justify-end' : 'justify-start')}>
      <div onClick={onClick}
        className={clsx('max-w-[86%] rounded-lg px-3.5 py-2.5 transition', onClick && 'cursor-pointer',
          doc ? 'rounded-br-md' : 'rounded-bl-md', boxed && 'ring-[3px] ring-offset-2 ring-[#108A80]')}
        style={doc ? { background: dark ? '#0f766e' : '#EBF6F5' } : { background: dark ? 'rgba(255,255,255,.1)' : '#fff', border: dark ? undefined : '1px solid #E4E7EC' }}>
        <div className={clsx('mb-1 flex items-center gap-1.5 text-[11.5px] font-semibold', dark ? 'text-white/70' : 'text-text3')}>
          <span>{doc ? 'Doctor' : s.speaker === 'patient' ? 'Patient' : 'Other'}</span><span>·</span><span className="tabular-nums">{s.at}</span><Lang l={s.language} />
          {s.unclear && <span className="text-watch">· words unclear</span>}
        </div>
        <Spoken parts={s.parts} className={clsx('text-[15px] leading-6', dark && 'text-white')} />
      </div>
    </div>
  )
}

/** Animated microphone waveform for a live recording. */
export function LiveWave({ live = true, bars = 64, color = '#108A80', height = 64 }: { live?: boolean; bars?: number; color?: string; height?: number }) {
  const [t, setT] = useState(0)
  useEffect(() => { if (!live) return; const i = setInterval(() => setT((x) => x + 1), 120); return () => clearInterval(i) }, [live])
  const base = useMemo(() => Array.from({ length: bars }, (_, i) => 0.25 + 0.75 * Math.abs(Math.sin(i * 0.7) * Math.cos(i * 0.23))), [bars])
  return (
    <div className="flex items-center gap-[3px]" style={{ height }}>
      {base.map((b, i) => {
        const h = live ? Math.max(0.12, b * (0.55 + 0.45 * Math.abs(Math.sin((t + i) * 0.55)))) : 0.12
        return <span key={i} className="flex-1 rounded-full transition-all duration-100" style={{ height: `${h * 100}%`, background: color, opacity: 0.55 + h * 0.45 }} />
      })}
    </div>
  )
}

export function StepHeader({ step }: { step: 0 | 1 | 2 }) {
  return <div className="max-w-md"><Steps color="scribe" steps={['Note', 'Prescription', 'Sign']} current={step} /></div>
}

/** Download a file from the API with the signed-in token. */
export async function downloadFile(path: string, filename: string) {
  const r = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${tokenStore.get()}` } })
  const url = URL.createObjectURL(await r.blob())
  Object.assign(document.createElement('a'), { href: url, download: filename }).click()
  URL.revokeObjectURL(url)
}
