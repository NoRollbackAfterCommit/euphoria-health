import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, Check, MessageSquarePlus, NotebookPen, Phone, SlidersHorizontal, Target, TrendingUp } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { TrendChart } from '../../../components/charts'
import { Async, Avatar, BackLink, Button, Card, EmptyState, Panel, SampleDataChip, StatusChip, Textarea, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDate, fmtDay } from '../../../lib/format'
import { dayStateMeta, ExerciseFigure, flagMeta, painColor, taskMeta } from '../lib'
import type { PatientProgress as PatientProgressData } from '../types'

export function PatientProgress() {
  const { pid } = useParams()
  const nav = useNavigate()
  const qc = useQueryClient()
  const [ex, setEx] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const q = useQuery({ queryKey: ['physio', 'patient', pid, ex], queryFn: () => api<PatientProgressData>(`/physio/patients/${pid}${ex ? `?exercise_id=${ex}` : ''}`), placeholderData: (p) => p })
  const addNote = useMutation({ mutationFn: () => post(`/physio/patients/${pid}/notes`, { body: note }), onSuccess: () => { setNote(''); qc.invalidateQueries({ queryKey: ['physio', 'patient', pid] }) } })
  const seen = useMutation({ mutationFn: (id: string) => post(`/physio/tasks/${id}/seen`, {}), onSuccess: () => qc.invalidateQueries({ queryKey: ['physio'] }) })
  return (
    <Async q={q}>{(d) => {
      const m = d.task ? taskMeta(d.task.kind) : flagMeta.on_track
      const pts = d.sessions.filter((s) => s.best_angle != null).map((s) => ({ day: fmtDay(s.started_at), angle: s.best_angle }))
      const target = d.target_angle
      const pain = d.sessions.slice(-14).map((s) => ({ day: fmtDay(s.started_at), pain: s.pain_score }))
      return (
        <div className="space-y-5">
          <BackLink to="/physio" label="patients" />
          <Card className="p-5" accent="physio">
            <div className="flex flex-wrap items-center gap-4">
              <Avatar name={d.patient.full_name} size={56} />
              <div className="flex-1 min-w-[200px]">
                <h1 className="text-[21px] leading-7">{d.patient.full_name}</h1>
                <div className="text-text2 text-[14px]">{d.patient.age} y · {d.programme?.condition ?? 'No programme'} · {d.patient.mrn}</div>
              </div>
              <StatusChip status={m.status} icon={m.icon}>{d.task ? m.label : 'On programme'}</StatusChip>
              <SampleDataChip />
              <a href={`tel:${d.patient.phone}`}><Button variant="secondary" icon={Phone}>Call patient</Button></a>
              <Button  icon={SlidersHorizontal} onClick={() => nav(`/physio/patients/${pid}/prescribe`)}>Adjust the programme</Button>
            </div>
            {d.task && (
              <div className="mt-4 flex flex-wrap items-center gap-3 rounded-lg px-4 py-3" style={{ background: `${m.hex}14` }}>
                <m.icon className="size-5" style={{ color: m.hex }} /><b>{d.task.title}</b><span className="text-text2">{d.task.detail}</span>
                <Button size="sm" variant="secondary" icon={Check} className="ml-auto" loading={seen.isPending} onClick={() => seen.mutate(d.task!.id)}>Mark as seen</Button>
              </div>
            )}
          </Card>
          {!d.programme || d.sessions.length === 0 ? (
            <Card><EmptyState icon={CalendarDays} color="physio" title="No sessions yet" hint="The first session will show here after it syncs from the phone." /></Card>
          ) : (
            <>
              <div className="flex flex-wrap gap-2">
                {d.exercises.map((e) => (
                  <button key={e.exercise_id} onClick={() => setEx(e.exercise_id)} className={clsx('flex items-center gap-2 rounded-lg border-2 bg-white py-1.5 pl-1.5 pr-3 cursor-pointer', d.exercise_id === e.exercise_id ? 'border-physio-500' : 'border-line')}>
                    <ExerciseFigure drawing={e.drawing_key} size={d.exercise_id === e.exercise_id ? 56 : 36} animate={d.exercise_id === e.exercise_id} /><span className="text-[14px] font-semibold">{e.name}</span>
                    {!e.days_of_week?.length && <StatusChip status="neutral">Paused</StatusChip>}
                  </button>
                ))}
              </div>
              <div className="grid gap-5 lg:grid-cols-[1.6fr_1fr]">
                <Panel title="Range of motion toward target" icon={TrendingUp} color="physio"
                  action={<div className="flex gap-2"><span className="rounded-lg bg-physio-100 px-3 py-1 text-[13px] text-physio-700"><b className="font-semibold text-[16px]">{d.first_angle != null ? Math.round(d.first_angle) : '—'}° → {d.last_angle != null ? Math.round(d.last_angle) : '—'}°</b></span><span className="inline-flex items-center gap-1 rounded-lg bg-claims-100 px-3 py-1 text-[13px] text-claims-700"><Target className="size-4" />{target != null ? `${Math.round(target)}°` : '[ANGLE]'}</span></div>}>
                  <TrendChart data={pts} x="day" series={[{ key: 'angle', label: 'Best angle', color: '#17A05D' }]} unit="°" height={260} band={target != null ? [target - 5, target + 5] : undefined} />
                  <p className="text-[12.5px] text-text3">Best angle each session. Green band: target ± 5°.</p>
                </Panel>
                <Panel title="Pain after each session" icon={Target} color="physio">
                  <ResponsiveContainer width="100%" height={260}>
                    <BarChart data={pain} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                      <CartesianGrid stroke="#E4E7EC" vertical={false} />
                      <XAxis dataKey="day" stroke="#5D6B82" fontSize={11} tickLine={false} axisLine={false} interval={2} />
                      <YAxis domain={[0, 10]} stroke="#5D6B82" fontSize={12} tickLine={false} axisLine={false} />
                      <Tooltip contentStyle={{ borderRadius: 12, fontSize: 13 }} />
                      <Bar dataKey="pain" name="Pain (0–10)" radius={[6, 6, 0, 0]} maxBarSize={22}>{pain.map((p, i: number) => <Cell key={i} fill={painColor(p.pain)} />)}</Bar>
                    </BarChart>
                  </ResponsiveContainer>
                  <div className="flex gap-3 text-[12.5px] text-text2">{[['#17A05D', '0–3'], ['#D48806', '4–6'], ['#D92D20', '7–10']].map(([c, l]) => <span key={l} className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-full" style={{ background: c }} />{l}</span>)}</div>
                </Panel>
              </div>
              <Panel title="Sessions by week" icon={CalendarDays} color="physio">
                <div className="grid grid-cols-[90px_repeat(7,1fr)] gap-1.5 text-center text-[12px]">
                  <span />{['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((x) => <span key={x} className="font-semibold text-text3">{x}</span>)}
                  {d.grid.map((w) => (
                    <div key={w.week_start} className="contents">
                      <span className="self-center text-left text-text3">{fmtDay(w.week_start)}</span>
                      {w.days.map((day) => {
                        const sm = dayStateMeta[day.state]
                        return (
                          <button key={day.day} disabled={!day.session_id} onClick={() => day.session_id && nav(`/physio/sessions/${day.session_id}`)} title={`${fmtDay(day.day)}: ${sm.label}`}
                            className={clsx('flex h-11 flex-col items-center justify-center rounded-lg border text-[11.5px] font-semibold', day.session_id ? 'cursor-pointer border-transparent hover:ring-2 hover:ring-physio-500' : 'border-line', day.state === 'today' && 'border-2 border-dashed border-eldercare-500')}
                            style={{ background: sm.hex, color: sm.text ?? (['done', 'high_pain', 'partial'].includes(day.state) ? '#fff' : '#5D6B82') }}>
                            {day.state === 'missed' ? 'Missed' : day.state === 'today' ? 'Today' : day.pain != null ? `Pain ${day.pain}` : ''}
                          </button>
                        )
                      })}
                    </div>
                  ))}
                </div>
                <div className="mt-3 flex flex-wrap gap-3 text-[12.5px] text-text2">{['done', 'partial', 'high_pain', 'missed', 'today', 'rest'].map((k) => <span key={k} className="inline-flex items-center gap-1.5"><span className="size-3 rounded border border-line" style={{ background: dayStateMeta[k].hex }} />{dayStateMeta[k].label}</span>)}</div>
              </Panel>
            </>
          )}
          <Panel title="Notes" icon={NotebookPen} color="physio">
            <div className="flex gap-2"><Textarea className="min-h-12" placeholder="Add a note" value={note} onChange={(e) => setNote(e.target.value)} /><Button icon={MessageSquarePlus} disabled={!note} loading={addNote.isPending} onClick={() => addNote.mutate()}>Add</Button></div>
            <div className="mt-3 space-y-2">{d.notes.map((n) => <div key={n.id} className="rounded-lg bg-mist p-3 text-[14px]"><div>{n.body}</div><div className="mt-1 text-[12px] text-text3">{n.author} · {fmtDate(n.created_at)}</div></div>)}</div>
          </Panel>
        </div>
      )
    }}</Async>
  )
}
