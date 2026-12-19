import { useQuery } from '@tanstack/react-query'
import { CalendarCheck, CircleHelp, Clock, HeartHandshake, Phone, PhoneCall, Siren, Stethoscope, UserPlus, UserRound } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Avatar, Button, Card, EmptyState, IconBubble, ModuleHero, SourceChip, Tabs, clsx } from '../../../components/ui'
import { api } from '../../../lib/api'
import { fmtDate, fmtTime } from '../../../lib/format'
import { AnswerGrid, HeardBubble, KIND, KindChip, LangChip, Waveform, conditionIcon, waiting, type CallDetail, type QueueItem } from '../lib'

type Summary = { red_flags: number; unclear: number; routine: number; calls_today: number; reached_today: number; still_to_call: number; reach_pct_30d: number }
type QueueRes = { counts: Record<string, number>; items: QueueItem[] }
type Task = QueueItem & {
  call_detail: CallDetail | null; flagged_answer_id: string | null; contact: { full_name: string; relation: string } | null
  consultant: string; follow_up: { due_on: string; status: string } | null; rule: string | null; enrolment: { phone: string } | null
}

export function Queue() {
  const nav = useNavigate()
  const [kind, setKind] = useState<string>('all')
  const [sel, setSel] = useState<string | null>(null)
  const s = useQuery({ queryKey: ['aftercare', 'summary'], queryFn: () => api<Summary>('/aftercare/summary') })
  const q = useQuery({ queryKey: ['aftercare', 'queue'], queryFn: () => api<QueueRes>('/aftercare/queue') })
  const items = (q.data?.items ?? []).filter((i) => kind === 'all' || i.kind === kind)
  const selected = sel ?? items[0]?.task_id ?? null

  return (
    <div className="space-y-5">
      <ModuleHero module="aftercare" icon={HeartHandshake} title="Aftercare queue"
        subtitle={s.data ? `${s.data.red_flags} red flags waiting for a call back` : 'Calls after discharge, red flags first'}
        actions={<Button variant="secondary" icon={UserPlus} onClick={() => nav('/aftercare/enrol')}>Enrol a patient</Button>}
        stats={s.data ? [
          { label: 'Red flags', value: s.data.red_flags, icon: Siren },
          { label: 'Unclear', value: s.data.unclear, icon: CircleHelp },
          { label: 'Routine', value: s.data.routine, icon: PhoneCall },
          { label: `of ${s.data.calls_today} calls reached`, value: s.data.reached_today, icon: CalendarCheck },
        ] : []} />

      <Async q={q}>{(d) => (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
          <div className="space-y-4">
            <Tabs color="aftercare" value={kind} onChange={(v) => { setKind(v); setSel(null) }} items={[
              { value: 'all', label: 'All', count: d.counts.all },
              { value: 'red_flag', label: 'Red flags', icon: Siren, count: d.counts.red_flag },
              { value: 'unclear_reply', label: 'Unclear', icon: CircleHelp, count: d.counts.unclear_reply },
              { value: 'routine', label: 'Routine', icon: PhoneCall, count: d.counts.routine },
            ]} />
            {items.length === 0 && <EmptyState color="aftercare" icon={CalendarCheck} title="Queue is clear" hint="New replies arrive here after each call." />}
            {(['red_flag', 'unclear_reply', 'routine', 'hand_over'] as const).map((k) => {
              const group = items.filter((i) => i.kind === k)
              if (!group.length) return null
              const meta = KIND[k]
              return (
                <div key={k} className="space-y-2">
                  <div className="flex items-center gap-2 px-1 text-[13px] font-semibold" style={{ color: meta.hex }}>
                    <meta.icon className="size-4" />{meta.label}{k === 'red_flag' && <span className="text-text3 font-medium">· call back first</span>}
                  </div>
                  {group.map((i) => <Row key={i.task_id} i={i} active={selected === i.task_id} onClick={() => setSel(i.task_id)} />)}
                </div>
              )
            })}
          </div>
          {selected ? <Side id={selected} /> : null}
        </div>
      )}</Async>
    </div>
  )
}

function Row({ i, active, onClick }: { i: QueueItem; active: boolean; onClick: () => void }) {
  const k = KIND[i.kind] ?? KIND.routine
  const Cond = conditionIcon(i.condition)
  return (
    <div onClick={onClick}
      className={clsx('flex cursor-pointer items-center gap-3 rounded-2xl border bg-white py-3 pl-0 pr-3.5 transition hover:-translate-y-px hover:shadow-[0_8px_20px_-12px_rgba(14,22,51,.3)]', active ? 'ring-2' : 'border-line')}
      style={active ? { borderColor: k.hex, boxShadow: `0 0 0 3px ${k.hex}22` } : undefined}>
      <span className="h-12 w-1.5 shrink-0 rounded-r-full" style={{ background: k.hex }} />
      <span className="inline-flex size-11 shrink-0 items-center justify-center rounded-2xl" style={{ background: k.tint, color: k.hex }}><k.icon className="size-5" /></span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2"><b className="truncate">{i.patient.name}</b><span className="text-text3 text-[13px]">{i.patient.age}</span></div>
        <div className="truncate text-[14px]" style={{ color: i.kind === 'red_flag' ? '#be123c' : undefined }}>{i.title}</div>
        <div className="mt-0.5 flex items-center gap-1.5 text-[12.5px] text-text3"><Cond className="size-3.5" />Day {i.call.day} · {i.condition}</div>
      </div>
      <span className={clsx('inline-flex h-7 shrink-0 items-center gap-1 rounded-full px-2.5 text-[12.5px] font-bold', i.waiting_min > 30 && i.kind === 'red_flag' ? 'bg-critical text-white' : 'bg-mist text-text2')}>
        <Clock className="size-3.5" />{waiting(i.waiting_min)}
      </span>
    </div>
  )
}

function Side({ id }: { id: string }) {
  const nav = useNavigate()
  const t = useQuery({ queryKey: ['aftercare', 'task', id], queryFn: () => api<Task>(`/aftercare/tasks/${id}`) })
  return (
    <Async q={t}>{(d) => {
      const flagged = d.call_detail?.answers.find((a) => a.id === d.flagged_answer_id)
      const others = d.call_detail?.answers.filter((a) => a.id !== d.flagged_answer_id) ?? []
      const k = KIND[d.kind] ?? KIND.routine
      return (
        <Card className="h-fit overflow-hidden xl:sticky xl:top-0">
          <div className="p-5" style={{ background: `linear-gradient(135deg, ${k.tint}, #fff)` }}>
            <div className="flex items-start gap-3">
              <Avatar name={d.patient.name} size={48} />
              <div className="flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2"><h2 className="text-[20px]">{d.patient.name}, {d.patient.age}</h2><KindChip kind={d.kind} /></div>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-[13px] text-text2">
                  <span className="inline-flex items-center gap-1">{(() => { const C = conditionIcon(d.condition); return <C className="size-4" /> })()}{d.condition}</span>
                  <span>· Day {d.call.day} call {fmtTime(d.call.due_at)}</span><LangChip lang={d.language} />
                </div>
              </div>
            </div>
            <div className="mt-4 text-[13px] font-semibold" style={{ color: k.hex }}>{d.title}</div>
            {flagged && (
              <div className="mt-2 space-y-2">
                <div className="text-[12.5px] text-text3">Q{flagged.position}: {flagged.text_en}</div>
                <HeardBubble heard={flagged.heard} en={flagged.heard_en} tone={k.hex} />
                <div className="flex flex-wrap items-center gap-2 text-[12.5px]">
                  {flagged.is_unclear ? <span className="text-watch font-semibold">No allowed answer matched</span> : <span className="font-semibold">Matched “{flagged.matched_label}”</span>}
                  <SourceChip>Recording {Math.floor(flagged.at_s / 60)}:{String(flagged.at_s % 60).padStart(2, '0')}</SourceChip>
                </div>
              </div>
            )}
          </div>
          <div className="space-y-4 p-5">
            {d.call_detail?.duration_s ? (
              <Waveform duration={d.call_detail.duration_s} seed={d.task_id} compact
                markers={flagged ? [{ at: flagged.at_s, color: k.hex, label: 'Flagged answer' }] : []} />
            ) : null}
            <div className="grid grid-cols-2 gap-2">
              <Fact icon={Phone} label="Phone" value={d.enrolment?.phone ?? '[PHONE]'} />
              <Fact icon={UserRound} label="Family" value={d.contact ? `${d.contact.full_name}, ${d.contact.relation}` : '—'} />
              <Fact icon={Stethoscope} label="Consultant" value={d.consultant} />
              <Fact icon={CalendarCheck} label="Follow-up" value={d.follow_up ? fmtDate(d.follow_up.due_on) : 'To book'} />
            </div>
            {others.length > 0 && (
              <div>
                <div className="mb-2 text-[13px] font-semibold text-text2">Other answers</div>
                <AnswerGrid answers={others} />
              </div>
            )}
            <div className="flex flex-wrap gap-2 pt-1">
              <Button icon={PhoneCall} onClick={() => nav(`/aftercare/task/${d.task_id}`)} className="!bg-[#EC4899] hover:!bg-[#db2777]">Listen and call back</Button>
              <Button variant="secondary" onClick={() => nav(`/aftercare/patient/${d.enrolment_id}`)}>Aftercare record</Button>
            </div>
          </div>
        </Card>
      )
    }}</Async>
  )
}

function Fact({ icon, label, value }: { icon: typeof Phone; label: string; value: string }) {
  return (
    <div className="flex items-center gap-2.5 rounded-xl bg-mist px-3 py-2">
      <IconBubble icon={icon} color="aftercare" size="sm" />
      <div className="min-w-0"><div className="text-[12px] text-text3">{label}</div><div className="truncate text-[13.5px] font-semibold">{value}</div></div>
    </div>
  )
}
