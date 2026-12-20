import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Ambulance, CalendarClock, CalendarCheck, CheckCircle2, Clock, Hospital, Phone, PhoneCall, PhoneOff, Pill, ShieldCheck, Stethoscope,
  ThumbsUp, UserRound, Users,
} from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { ApprovalBar, Async, Avatar, BackLink, Button, Card, LocalAIBadge, Panel, SourceChip, StatusChip, Textarea, Toggle, clsx } from '../../../components/ui'
import { useAuth } from '../../../lib/auth'
import { useDeployment } from '../../../lib/deployment'
import { api, post } from '../../../lib/api'
import { fmtDate, fmtDateTime, fmtTime, mmss } from '../../../lib/format'
import { AnswerPill, KIND, KindChip, LangChip, Waveform, Fact, ConditionIcon, waiting, type CallDetail, type QueueItem, Choice } from '../lib'

type Task = QueueItem & {
  call_detail: CallDetail | null; flagged_answer_id: string | null
  red_flag: { closed_by: string | null; closed_at: string | null; outcome: string | null; outcome_note: string | null } | null
  enrolment: { phone: string; discharged_at: string | null; ward: string | null; version_no: number; script_name: string } | null
  contact: { full_name: string; relation: string; phone: string } | null; consultant: string
  follow_up: { due_on: string; status: string } | null; medicines: string[]; medicines_source: string
  consent_line: { text: string; heard: string; heard_en: string; at_s: number }; closing_line: string | null; rule: string | null
}

const WHO = [
  { v: 'patient', label: 'Patient', icon: UserRound },
  { v: 'family', label: 'Family', icon: Users },
  { v: 'no_answer', label: 'No answer', icon: PhoneOff },
] as const
const ADVICE = [
  { v: 'emergency_now', label: 'Emergency now', icon: Ambulance, hex: '#D92D20' },
  { v: 'see_consultant_today', label: 'See consultant today', icon: Stethoscope, hex: '#7A5AC8' },
  { v: 'visit_earlier', label: 'Visit moved earlier', icon: CalendarClock, hex: '#3A7CC0' },
  { v: 'keep_plan', label: 'Keep to plan', icon: ThumbsUp, hex: '#17A05D' },
  { v: 'false_alarm', label: 'False alarm', icon: CheckCircle2, hex: '#94A3B8' },
] as const

export function RedFlagTask() {
  const { id = '' } = useParams()
  const t = useQuery({ queryKey: ['aftercare', 'task', id], queryFn: () => api<Task>(`/aftercare/tasks/${id}`) })
  return (
    <div className="space-y-5">
      <BackLink to="/aftercare" label="queue" />
      <Async q={t}>{(d) => <Body d={d} />}</Async>
    </div>
  )
}

function Body({ d }: { d: Task }) {
  const dep = useDeployment()
  const qc = useQueryClient()
  const { me } = useAuth()
  const k = KIND[d.kind] ?? KIND.routine
  const [jump, setJump] = useState<number | undefined>()
  const [who, setWho] = useState<string>('')
  const [advice, setAdvice] = useState<string>('')
  const [note, setNote] = useState('')
  const [toConsultant, setToConsultant] = useState(d.kind === 'red_flag')
  const [handOver, setHandOver] = useState(false)
  const [dialled, setDialled] = useState(d.status === 'in_progress')
  const [closedNow] = useState(() => new Date().toISOString())
  const callBack = useMutation({ mutationFn: () => post<{ dial: string }>(`/aftercare/tasks/${d.task_id}/call-back`), onSuccess: () => setDialled(true) })
  const close = useMutation({
    mutationFn: () => post(`/aftercare/tasks/${d.task_id}/outcome`, { spoke_to: who, advice: who === 'no_answer' ? null : advice, note, send_to_consultant: toConsultant, hand_over: handOver }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['aftercare'] }),
  })
  const call = d.call_detail
  const closed = d.status === 'done' || close.isSuccess
  const ready = who === 'no_answer' || (who && advice)

  return (
    <>
      <div className="rounded-[10px] border border-line bg-white p-5" style={{ borderLeft: `3px solid ${k.hex}` }}>
        <div className="relative flex flex-wrap items-center gap-4">
          <Avatar name={d.patient.name} size={44} />
          <div className="flex-1 min-w-[240px]">
            <h1 className="text-[21px] leading-7">{d.title}</h1>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-[14px] text-text3">
              <b>{d.patient.name}, {d.patient.age}</b><span>·</span><ConditionIcon condition={d.condition} className="size-4" />{d.condition}<span>·</span>Day {d.call.day}, {fmtTime(d.call.due_at)}
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <span className="inline-flex h-8 items-center gap-1.5 rounded-md bg-subtle border border-line px-2 text-[13px] font-semibold"><k.icon className="size-4" />{k.label}</span>
            {!closed && <span className="inline-flex h-8 items-center gap-1.5 rounded-md bg-subtle border border-line px-2 text-[13px] font-semibold"><Clock className="size-4" />Waiting {waiting(d.waiting_min)}</span>}
            <span className="inline-flex h-8 items-center gap-1.5 rounded-md bg-subtle border border-line px-2 text-[13px] font-semibold"><ShieldCheck className="size-4" />Consent given</span>
          </div>
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <Panel title="Recording and transcript" color="aftercare" icon={PhoneCall} action={<LocalAIBadge label={dep.hospitalAI ? 'Transcribed on hospital server' : 'Transcript: demonstration mode'} />}>
          {call?.duration_s ? (
            <Waveform duration={call.duration_s} seed={call.id} startAt={jump}
              markers={[{ at: d.consent_line.at_s, color: '#17A05D', label: 'Consent' },
                ...call.answers.map((a) => ({ at: a.at_s, color: a.is_red_flag ? '#D92D20' : a.is_unclear ? '#D48806' : '#CBD5E1', label: `Q${a.position}` }))]} />
          ) : <StatusChip status="neutral">No recording on this call</StatusChip>}
          <div className="mt-5 space-y-3">
            <Line at={d.consent_line.at_s} q="Consent line" heard={d.consent_line.heard} en={d.consent_line.heard_en}
              chip={<StatusChip status="good" icon={ShieldCheck}>Consent given</StatusChip>} onPlay={() => setJump(d.consent_line.at_s)} />
            {call?.answers.map((a) => (
              <Line key={a.id} at={a.at_s} q={`${a.position}. ${a.text_en}`} heard={a.heard} en={a.heard_en} hot={a.id === d.flagged_answer_id ? k.hex : undefined}
                chip={<AnswerPill a={a} />} onPlay={() => setJump(a.at_s)}
                extra={a.id === d.flagged_answer_id ? (
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-[12.5px]">
                    <SourceChip onClick={() => setJump(a.at_s)}>Recording {mmss(a.at_s)}–{mmss(a.at_s + 9)}</SourceChip>
                    {d.rule && <span className="text-text2">{d.rule}</span>}
                    {d.enrolment && <span className="text-text3">· {d.enrolment.script_name} v{d.enrolment.version_no}</span>}
                  </div>
                ) : null} />
            ))}
            {d.closing_line && (
              <div className="rounded-lg border border-dashed border-[#F43F5E66] bg-[#FFF5F7] p-3 text-[13.5px]">
                <div className="mb-1 text-[12px] font-semibold text-[#be123c]">Closing line · read because of the red flag</div>{d.closing_line}
              </div>
            )}
          </div>
        </Panel>

        <div className="space-y-5">
          <Panel title="Before you call" color="aftercare" icon={Hospital}>
            <div className="grid grid-cols-2 gap-2">
              <Fact boxed icon={Hospital} label="Discharged" value={d.enrolment?.discharged_at ? `${fmtDate(d.enrolment.discharged_at)}${d.enrolment.ward ? `, ${d.enrolment.ward}` : ''}` : '—'} />
              <Fact boxed icon={Stethoscope} label="Consultant" value={d.consultant} />
              <Fact boxed icon={Users} label="Family" value={d.contact ? `${d.contact.full_name}, ${d.contact.relation}` : '—'} />
              <Fact boxed icon={CalendarCheck} label="Follow-up" value={d.follow_up ? fmtDate(d.follow_up.due_on) : 'To book'} />
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg bg-mist px-3 py-2 text-[13.5px]">
              <Pill className="size-4 text-[#B5527A]" />{d.medicines.join(', ')}<SourceChip>{d.medicines_source}</SourceChip>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <Button icon={Phone} loading={callBack.isPending} onClick={() => callBack.mutate()} disabled={closed} className="!bg-[#B5527A] hover:!bg-[#A63D6B]">
                {dialled ? 'Calling…' : `Call back ${d.enrolment?.phone ?? '[PHONE]'}`}
              </Button>
              {d.contact && <Button variant="secondary" icon={Users} disabled={closed}>Call {d.contact.full_name.split(' ')[0]}</Button>}
              <LangChip lang={d.language} />
            </div>
          </Panel>

          {closed ? (
            <Card className="flex items-center gap-3 border-good/30 bg-good-bg p-5">
              <CheckCircle2 className="size-8 text-good" />
              <div>
                <div className="text-[15px] font-semibold">Task closed</div>
                <div className="text-[13.5px] text-text2">
                  by {d.red_flag?.closed_by ?? d.closed_by ?? me?.full_name} · {fmtDateTime(d.red_flag?.closed_at ?? d.closed_at ?? closedNow)}
                </div>
                {(d.red_flag?.outcome_note || note) && <div className="mt-1 text-[13.5px]">{d.red_flag?.outcome_note ?? note}</div>}
              </div>
            </Card>
          ) : (
            <Panel title="What happened on your call" color="aftercare" icon={PhoneCall}>
              <div className="text-[13px] font-semibold text-text2 mb-2">Who did you speak to?</div>
              <div className="grid grid-cols-3 gap-2">
                {WHO.map((w) => (
                  <Choice key={w.v} on={who === w.v} onClick={() => setWho(w.v)} icon={w.icon} label={w.label} hex="#B5527A" />
                ))}
              </div>
              {who !== 'no_answer' && (
                <>
                  <div className="mt-4 mb-2 text-[13px] font-semibold text-text2">What did you advise?</div>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                    {ADVICE.map((a) => <Choice key={a.v} on={advice === a.v} onClick={() => setAdvice(a.v)} icon={a.icon} label={a.label} hex={a.hex} />)}
                  </div>
                </>
              )}
              <div className="mt-4"><Textarea placeholder="Note for the record" value={note} onChange={(e) => setNote(e.target.value)} className="min-h-20" /></div>
              <div className="mt-3 flex flex-wrap gap-5">
                <Toggle checked={toConsultant} onChange={setToConsultant} label={`Also send to ${d.consultant}`} />
                <Toggle checked={handOver} onChange={setHandOver} label="Hand over to duty doctor" />
              </div>
            </Panel>
          )}
        </div>
      </div>
      {!closed && me && (
        <div className={clsx(!ready && 'opacity-90')}>
          <ApprovalBar who={me.full_name} role="Care coordinator" primary={ready ? 'Close task' : 'Choose who and what first'} primaryIcon={CheckCircle2}
            loading={close.isPending} onPrimary={() => ready && close.mutate()} />
          {close.error && <div className="mt-2 text-[13px] text-critical">{close.error.message}</div>}
        </div>
      )}
      <div className="flex justify-end"><KindChip kind={d.kind} /></div>
    </>
  )
}

function Line({ at, q, heard, en, chip, hot, extra, onPlay }: {
  at: number; q: string; heard: string | null; en: string | null; chip: React.ReactNode; hot?: string; extra?: React.ReactNode; onPlay: () => void
}) {
  return (
    <div className={clsx('flex gap-3 rounded-lg p-3 transition', hot ? 'border-2' : 'border border-transparent hover:bg-mist')} style={hot ? { borderColor: hot, background: `${hot}0D` } : undefined}>
      <button type="button" onClick={onPlay} className="h-7 w-12 shrink-0 cursor-pointer rounded-lg bg-mist text-[12px] font-semibold tabular-nums text-text2 hover:bg-[#FAF0F4]">{mmss(at)}</button>
      <div className="min-w-0 flex-1">
        <div className="text-[12.5px] text-text3">{q}</div>
        {heard && <div className="mt-0.5 text-[15px] font-semibold">{heard}</div>}
        {en && <div className="text-[13px] text-text2">“{en}”</div>}
        {extra}
      </div>
      <div className="shrink-0">{chip}</div>
    </div>
  )
}


