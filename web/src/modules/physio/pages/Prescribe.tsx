import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, CheckCircle2, Minus, Plus, Save, Search, Send, Smartphone } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Async, BackLink, Button, Card, StickyBar, Field, Input, Modal, PageTitle, Panel, SampleDataChip, Select, StatusChip, Textarea, Toggle, clsx } from '../../../components/ui'
import { useResetOn } from '../../../lib/hooks'
import { api, post, put } from '../../../lib/api'
import { fmtDateTime } from '../../../lib/format'
import { ExerciseFigure } from '../lib'
import type { ProgrammeEdit, ProgrammeSaved, ProgrammeSent } from '../types'

type Row = { exercise_id: string; name: string; name_bn: string | null; drawing_key: string | null; sets: number; repetitions: number; hold_seconds: number | null; target_angle: number | null; side: string; days_of_week: number[]; enabled: boolean; changed?: boolean }
const LIB_MAX = 60 // exercises listed at once in "Add from the library" (~225 in all)
const DAYS = ['M', 'T', 'W', 'T', 'F', 'S', 'S']
const bnNum = (n: number | string) => String(n).replace(/\d/g, (x) => '০১২৩৪৫৬৭৮৯'[+x])

function Stepper({ label, value, onChange, step = 1, unit }: { label: string; value: number | null; onChange: (v: number) => void; step?: number; unit?: string }) {
  return (
    <div className="text-center">
      <div className="text-[11.5px] text-text3">{label}</div>
      <div className="mt-0.5 inline-flex items-center rounded-lg border border-line bg-white">
        <button className="px-1.5 py-1.5 text-text3 hover:text-midnight cursor-pointer" onClick={() => onChange(Math.max(0, (value ?? 0) - step))} aria-label={`Less ${label}`}><Minus className="size-3.5" /></button>
        <span className="min-w-9 font-semibold text-[16px]">{value ?? '—'}{unit}</span>
        <button className="px-1.5 py-1.5 text-text3 hover:text-midnight cursor-pointer" onClick={() => onChange((value ?? 0) + step)} aria-label={`More ${label}`}><Plus className="size-3.5" /></button>
      </div>
    </div>
  )
}

export function Prescribe() {
  const { pid } = useParams()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['physio', 'programme', pid], queryFn: () => api<ProgrammeEdit>(`/physio/patients/${pid}/programme`) })
  const [rows, setRows] = useState<Row[]>([])
  const [reminder, setReminder] = useState('08:30')
  const [msg, setMsg] = useState('')
  const [lib, setLib] = useState(false)
  const [find, setFind] = useState('')
  useResetOn([q.data], () => {
    if (!q.data) return
    setRows(q.data.exercises.map((e) => ({ ...e, enabled: (e.days_of_week ?? []).length > 0, days_of_week: (e.days_of_week ?? []).length ? e.days_of_week : [1, 2, 3, 4, 5, 6] })))
    if (q.data.reminders?.[0]) setReminder(q.data.reminders[0].time_of_day.slice(0, 5))
  })
  const upd = (i: number, patch: Partial<Row>) => setRows((r) => r.map((x, j) => (j === i ? { ...x, ...patch, changed: true } : x)))
  const body = () => ({ exercises: rows.map(({ exercise_id, sets, repetitions, hold_seconds, target_angle, side, days_of_week, enabled }) => ({ exercise_id, sets, repetitions, hold_seconds, target_angle, side, days_of_week, enabled })), reminder_time: reminder })
  const save = useMutation({ mutationFn: () => put<ProgrammeSaved>(`/physio/programmes/${q.data!.programme!.id}`, body()) })
  const send = useMutation({
    mutationFn: async () => { await put(`/physio/programmes/${q.data!.programme!.id}`, body()); return post<ProgrammeSent>(`/physio/programmes/${q.data!.programme!.id}/send`, { message: msg || undefined }) },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['physio'] }),
  })
  const invalid = rows.some((r) => r.enabled && (r.sets < 1 || r.repetitions < 1))
  return (
    <Async q={q}>{(d) => (
      <div className="space-y-5">
        <BackLink to={`/physio/patients/${pid}`} label="progress" />
        <PageTitle title={`Programme for ${d.patient.full_name}`} subtitle={d.programme?.condition}
          actions={<><SampleDataChip />{d.sent && <StatusChip status="good" icon={CheckCircle2}>Sent by {d.sent.by}, {fmtDateTime(d.sent.decided_at)}</StatusChip>}</>} />
        <div className="grid gap-5 xl:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            {rows.map((r, i) => (
              <Card key={r.exercise_id} className={clsx('p-4', !r.enabled && 'opacity-60', r.changed && 'ring-2 ring-claims-500/40')}>
                <div className="flex flex-wrap items-center gap-4">
                  <ExerciseFigure drawing={r.drawing_key} size={72} />
                  <div className="min-w-[160px] flex-1"><div className="text-[15px] font-semibold">{r.name}</div><div className="text-[13px] text-text3">{r.name_bn}</div>
                    <div className="mt-1 flex gap-1.5">{r.changed && <StatusChip status="watch">Changed</StatusChip>}{!r.enabled && <StatusChip status="neutral">Paused</StatusChip>}</div></div>
                  <Stepper label="Sets" value={r.sets} onChange={(v) => upd(i, { sets: v })} />
                  <Stepper label="Reps" value={r.repetitions} onChange={(v) => upd(i, { repetitions: v })} />
                  <Stepper label="Hold" value={r.hold_seconds} unit="s" onChange={(v) => upd(i, { hold_seconds: v })} />
                  <Stepper label="Target" value={r.target_angle != null ? Math.round(r.target_angle) : null} unit="°" step={5} onChange={(v) => upd(i, { target_angle: v })} />
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-line pt-3">
                  <div className="flex gap-1">{DAYS.map((x, k) => {
                    const on = r.days_of_week.includes(k + 1)
                    return <button key={k} onClick={() => upd(i, { days_of_week: on ? r.days_of_week.filter((y) => y !== k + 1) : [...r.days_of_week, k + 1].sort() })}
                      className={clsx('size-8 rounded-full text-[12.5px] font-semibold cursor-pointer', on ? 'bg-physio-500 text-white' : 'bg-mist text-text3')}>{x}</button>
                  })}</div>
                  <Select className="max-w-[130px]" value={r.side} onChange={(e) => upd(i, { side: e.target.value })}><option value="left">Left</option><option value="right">Right</option><option value="both">Both</option></Select>
                  {(r.sets < 1 || r.repetitions < 1) && r.enabled && <span className="text-[13px] text-critical">Sets and reps must be at least 1</span>}
                  <span className="ml-auto"><Toggle checked={r.enabled} onChange={(v) => upd(i, { enabled: v })} label={r.enabled ? 'On' : 'Paused'} /></span>
                </div>
              </Card>
            ))}
            <Button variant="secondary" icon={Plus} onClick={() => setLib(true)}>Add from the exercise library</Button>
            <div className="grid gap-4 lg:grid-cols-2">
              <Panel title="Reminders and cues" icon={Bell} color="physio" bodyClass="space-y-3">
                <Field label="Reminder time"><Input type="time" value={reminder} onChange={(e) => setReminder(e.target.value)} /></Field>
                <Field label="Cue language"><Select defaultValue="bn"><option value="bn">বাংলা Bengali</option><option value="en">English</option><option value="hi">हिंदी Hindi</option></Select></Field>
              </Panel>
              <Panel title="Task limits for this patient" icon={Bell} color="physio" bodyClass="space-y-2">
                {Object.entries({ 'Pain after a session': d.limits.high_pain, 'Drop in best angle': d.limits.range_drop, 'Days without a session': d.limits.missed_days }).map(([l, v]) => (
                  <div key={l} className="flex items-center gap-3 rounded-lg bg-mist px-3 py-2"><span className="flex-1 text-[14px]">{l}</span><span className="rounded-lg bg-white px-2 py-1 font-semibold text-[14px]">{v as string}</span></div>
                ))}
              </Panel>
            </div>
            <Panel title="Note to the patient" icon={Send} color="physio"><Textarea placeholder="Short and kind. Shown in Bengali on her phone." value={msg} onChange={(e) => setMsg(e.target.value)} /></Panel>
            <StickyBar>
              <span className="flex-1 text-[14px] text-text2">{rows.filter((r) => r.changed).length} changed · {rows.filter((r) => r.enabled).length} on</span>
              {save.data && <StatusChip status="info">Draft saved</StatusChip>}
              <Button variant="secondary" icon={Save} disabled={invalid} loading={save.isPending} onClick={() => save.mutate()}>Save as a draft</Button>
              <Button  icon={Send} disabled={invalid} loading={send.isPending} onClick={() => send.mutate()}>Send to her phone</Button>
            </StickyBar>
          </div>
          <div className="xl:sticky xl:top-4 h-fit">
            <div className="mb-2 flex items-center gap-2 text-[13px] font-semibold text-text3"><Smartphone className="size-4" />What she will see</div>
            <div className="mx-auto w-[300px] rounded-[38px] border-[10px] border-midnight bg-white p-4 shadow-[var(--shadow-overlay)]">
              <div className="mx-auto mb-3 h-1.5 w-20 rounded-full bg-midnight/80" />
              <div className="rounded-lg bg-physio-700 p-3 text-white"><div className="text-[12px] opacity-90">আজকের ব্যায়াম</div><div className="text-[19px] font-semibold leading-7">{bnNum(rows.filter((r) => r.enabled).length)}টি ব্যায়াম</div></div>
              <div className="mt-3 space-y-2">
                {rows.filter((r) => r.enabled).map((r) => (
                  <div key={r.exercise_id} className="flex items-center gap-2 rounded-lg border border-line p-2">
                    <ExerciseFigure drawing={r.drawing_key} size={40} />
                    <div className="min-w-0 flex-1"><div className="truncate text-[14px] font-semibold">{r.name_bn ?? r.name}</div><div className="text-[12px] text-text3">{bnNum(r.sets)} সেট × {bnNum(r.repetitions)} বার</div></div>
                  </div>
                ))}
              </div>
              <div className="mt-3 rounded-lg bg-physio-500 py-3 text-center text-[15px] font-semibold text-white">শুরু করুন</div>
              <div className="mt-2 text-center text-[11px] text-text3">ভিডিও ফোনেই থাকে, কোথাও পাঠানো হয় না</div>
            </div>
          </div>
        </div>
        <Modal open={lib} onClose={() => setLib(false)} title="Add from the library" wide>
          {(() => {
            const left = d.library.filter((e) => !rows.some((r) => r.exercise_id === e.id))
            const hits = left.filter((e) => !find || [e.name, e.name_bn ?? '', e.body_region ?? ''].some((x) => x.toLowerCase().includes(find.toLowerCase())))
            return (<>
          <div className="relative mb-3"><Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-text3" /><Input className="pl-9" autoFocus placeholder={`Find an exercise (${left.length} in the library)`} value={find} onChange={(e) => setFind(e.target.value)} /></div>
          {hits.length > LIB_MAX && <p className="mb-2 text-[12.5px] text-text3">Showing {LIB_MAX} of {hits.length}. Type to narrow the list.</p>}
          {hits.length === 0 && <p className="py-6 text-center text-[13px] text-text3">No exercise matches</p>}
          <div className="grid gap-3 sm:grid-cols-2">
            {hits.slice(0, LIB_MAX).map((e) => (
              <button key={e.id} className="flex items-center gap-3 rounded-lg border border-line p-3 text-left hover:border-physio-500 cursor-pointer"
                onClick={() => { setRows((r) => [...r, { exercise_id: e.id, name: e.name, name_bn: e.name_bn, drawing_key: e.drawing_key, sets: 2, repetitions: 10, hold_seconds: e.default_hold_seconds, target_angle: e.default_target_angle, side: 'both', days_of_week: [1, 2, 3, 4, 5, 6], enabled: true, changed: true }]); setLib(false) }}>
                <ExerciseFigure drawing={e.drawing_key} size={52} /><div><div className="font-semibold">{e.name}</div><div className="text-[12.5px] text-text3">{e.body_region} · {e.name_bn}</div></div>
              </button>
            ))}
          </div>
            </>)
          })()}
        </Modal>
      </div>
    )}</Async>
  )
}
