import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarCheck, CheckCircle2, ClipboardCheck, Pause, Pencil, Phone, Play, ShieldCheck, Siren, UserPlus, Users } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Async, Avatar, BackLink, Button, Card, Field, Input, Modal, Panel, Select, StatusChip } from '../../../components/ui'
import { api, patch, post } from '../../../lib/api'
import { fmtDate, fmtDateTime, fmtTime, LANG_LABEL } from '../../../lib/format'
import { AnswerGrid, CALL_STATE, CallStateChip, DayDots, LangChip, ConditionIcon, type CallDetail, type Patient } from '../lib'

type Rec = {
  id: string; status: string; paused: boolean; patient: Patient; phone: string; language: string; condition: string; protocol_id: string
  ward: string | null; bed: string | null; discharged_at: string | null; enrolled_at: string; enrolled_by: string | null; script_version: number
  consent: { at: string | null; method: string | null }; contact: { full_name: string; relation: string; phone: string } | null
  calls: (CallDetail & { on_call: boolean; tasks: { id: string; kind: string; title: string; status: string; created_at: string; closed_at: string | null; closed_by: string | null; rf_outcome: string | null; outcome_note: string | null }[] })[]
  follow_ups: { id: string; due_on: string; status: string; note: string | null }[]
}

export function Record() {
  const { id = '' } = useParams()
  const nav = useNavigate()
  const qc = useQueryClient()
  const [edit, setEdit] = useState(false)
  const r = useQuery({ queryKey: ['aftercare', 'record', id], queryFn: () => api<Rec>(`/aftercare/enrolments/${id}`) })
  const pause = useMutation({ mutationFn: (paused: boolean) => post(`/aftercare/enrolments/${id}/pause`, { paused }), onSuccess: () => qc.invalidateQueries({ queryKey: ['aftercare', 'record', id] }) })
  return (
    <div className="space-y-5">
      <BackLink to="/aftercare" label="queue" />
      <Async q={r}>{(d) => {
        return (
          <>
            <div className="relative overflow-hidden rounded-[20px] bg-gradient-to-br from-[#db2777] via-[#ec4899] to-[#8b5cf6] p-6 text-white">
              <ConditionIcon condition={d.condition} className="pointer-events-none absolute right-6 bottom-1 size-28 text-white/15" />
              <div className="relative flex flex-wrap items-center gap-4">
                <Avatar name={d.patient.name} size={60} />
                <div className="flex-1 min-w-[220px]">
                  <h1 className="text-[28px] leading-9">{d.patient.name}, {d.patient.age}</h1>
                  <div className="flex flex-wrap items-center gap-2 text-[14px] text-white/90"><ConditionIcon condition={d.condition} className="size-4" />{d.condition} · {d.patient.mrn} · discharged {fmtDate(d.discharged_at)}</div>
                </div>
                <DayDotsWhite calls={d.calls} />
              </div>
              <div className="relative mt-4 flex flex-wrap gap-2">
                <Button variant="secondary" icon={Phone}>Call {d.phone}</Button>
                <Button variant="secondary" icon={d.paused ? Play : Pause} loading={pause.isPending} onClick={() => pause.mutate(!d.paused)}>{d.paused ? 'Resume calls' : 'Pause calls'}</Button>
                <Button variant="secondary" icon={Pencil} onClick={() => setEdit(true)}>Phone, language, protocol</Button>
              </div>
            </div>

            <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
              <div className="relative space-y-4 pl-8">
                <span className="absolute left-[15px] top-2 bottom-2 w-0.5 rounded-full bg-gradient-to-b from-[#EC4899] to-[#8B5CF6] opacity-40" />
                <Node icon={UserPlus} hex="#8B5CF6">
                  <Card className="p-4">
                    <div className="flex flex-wrap items-center gap-2"><b>Enrolled</b><span className="text-text3 text-[13px]">{fmtDateTime(d.enrolled_at)} · {d.enrolled_by}</span></div>
                    <div className="mt-2 flex flex-wrap gap-2"><StatusChip status="good" icon={ShieldCheck}>Consent {d.consent.method}</StatusChip><LangChip lang={d.language} /><StatusChip status="info">Script v{d.script_version}</StatusChip></div>
                  </Card>
                </Node>
                {d.calls.map((c) => {
                  const st = c.on_call ? 'on_call' : c.status
                  const flag = c.answers.some((a) => a.is_red_flag)
                  const m = CALL_STATE[st] ?? CALL_STATE.scheduled
                  return (
                    <Node key={c.id} icon={flag ? Siren : m.icon} hex={flag ? '#F43F5E' : m.hex}>
                      <Card className="p-4">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-heading text-[17px]">Day {c.day}</span>
                          <span className="text-[13px] text-text3">{fmtDate(c.due_at)}, {fmtTime(c.due_at)}</span>
                          <CallStateChip state={st} />
                          {c.attempts.length > 1 && <span className="text-[12.5px] text-text3">{c.attempts.length} tries</span>}
                        </div>
                        {c.answers.length > 0 && <div className="mt-3"><AnswerGrid answers={c.answers} /></div>}
                        {c.tasks.map((t) => (
                          <div key={t.id} className="mt-3 flex flex-wrap items-center gap-2 rounded-xl bg-mist px-3 py-2 text-[13px]">
                            {t.status === 'done' ? <CheckCircle2 className="size-4 text-good" /> : <Siren className="size-4 text-critical" />}
                            <b>{t.title}</b>
                            {t.status === 'done'
                              ? <span className="text-text2">Closed by {t.closed_by} · {fmtDateTime(t.closed_at)}{t.outcome_note ? ` — ${t.outcome_note}` : ''}</span>
                              : <Button size="sm" variant="ghost" onClick={() => nav(`/aftercare/task/${t.id}`)}>Open task</Button>}
                          </div>
                        ))}
                      </Card>
                    </Node>
                  )
                })}
                {d.follow_ups.map((f) => (
                  <Node key={f.id} icon={CalendarCheck} hex={f.status === 'missed' ? '#F43F5E' : f.status === 'to_book' ? '#F59E0B' : '#0EA5E9'}>
                    <Card className="flex flex-wrap items-center gap-3 p-4">
                      <b>Follow-up visit</b><span className="text-[13px] text-text3">{fmtDate(f.due_on)}</span>
                      <StatusChip status={f.status === 'confirmed' || f.status === 'attended' ? 'good' : f.status === 'missed' ? 'critical' : 'watch'}>
                        {f.status === 'to_book' ? 'To book' : f.status[0].toUpperCase() + f.status.slice(1)}</StatusChip>
                      <Button size="sm" variant="secondary" className="ml-auto" onClick={() => nav('/aftercare/follow-ups')}>Move the visit</Button>
                    </Card>
                  </Node>
                ))}
              </div>
              <div className="space-y-4">
                <Panel title="Contact" color="aftercare" icon={Users}>
                  <dl className="space-y-2 text-[14px]">
                    <Row k="Phone" v={d.phone} /><Row k="Language" v={LANG_LABEL[d.language]} />
                    <Row k="Family" v={d.contact ? `${d.contact.full_name}, ${d.contact.relation}` : '—'} />
                    <Row k="Ward" v={d.ward ? `${d.ward}, bed ${d.bed}` : '—'} />
                  </dl>
                </Panel>
                <Panel title="Progress" color="aftercare" icon={ClipboardCheck}>
                  <DayDots calls={d.calls.map((c) => ({ day: c.day, status: c.on_call ? 'on_call' : c.status, flag: c.answers.some((a) => a.is_red_flag) }))} />
                  <div className="mt-3 text-[13px] text-text2">{d.calls.filter((c) => c.status === 'reached').length} of {d.calls.length} calls reached</div>
                </Panel>
              </div>
            </div>
            {edit && <EditModal d={d} onClose={() => setEdit(false)} />}
          </>
        )
      }}</Async>
    </div>
  )
}

function DayDotsWhite({ calls }: { calls: Rec['calls'] }) {
  return (
    <div className="rounded-2xl bg-white/95 px-3 py-2">
      <DayDots calls={calls.map((c) => ({ day: c.day, status: c.on_call ? 'on_call' : c.status, flag: c.answers.some((a) => a.is_red_flag) }))} />
    </div>
  )
}

function Node({ icon: Icon, hex, children }: { icon: typeof Phone; hex: string; children: React.ReactNode }) {
  return (
    <div className="relative">
      <span className="absolute -left-8 top-3 inline-flex size-8 items-center justify-center rounded-full text-white shadow" style={{ background: hex }}><Icon className="size-4" /></span>
      {children}
    </div>
  )
}

const Row = ({ k, v }: { k: string; v: string }) => <div className="flex justify-between gap-3"><dt className="text-text3">{k}</dt><dd className="font-semibold text-right">{v}</dd></div>

function EditModal({ d, onClose }: { d: Rec; onClose: () => void }) {
  const qc = useQueryClient()
  const [phone, setPhone] = useState(d.phone)
  const [lang, setLang] = useState(d.language)
  const [proto, setProto] = useState(d.protocol_id)
  const p = useQuery({ queryKey: ['aftercare', 'protocols'], queryFn: () => api<{ id: string; name: string }[]>('/aftercare/protocols') })
  const save = useMutation({ mutationFn: () => patch(`/aftercare/enrolments/${d.id}`, { phone, language: lang, protocol_id: proto }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['aftercare', 'record', d.id] }); onClose() } })
  return (
    <Modal open onClose={onClose} title="Change phone, language or protocol"
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button loading={save.isPending} onClick={() => save.mutate()}>Save</Button></>}>
      <div className="space-y-3">
        <Field label="Phone"><Input value={phone} onChange={(e) => setPhone(e.target.value)} /></Field>
        <Field label="Language"><Select value={lang} onChange={(e) => setLang(e.target.value)}>{Object.entries(LANG_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></Field>
        <Field label="Protocol"><Select value={proto} onChange={(e) => setProto(e.target.value)}>{p.data?.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</Select></Field>
      </div>
    </Modal>
  )
}
