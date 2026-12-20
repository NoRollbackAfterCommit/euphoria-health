import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, ChevronLeft, ChevronRight, Clock, Phone, SlidersHorizontal, Timer } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Async, BackLink, Button, Card, DataTable, PageTitle, Panel, SampleDataChip, StatusChip, Tabs, clsx } from '../../../components/ui'
import { api } from '../../../lib/api'
import { fmtDateTime } from '../../../lib/format'
import { ExerciseFigure, painColor } from '../lib'
import type { Session } from '../types'

const exState = { done: { l: 'Done', s: 'good' as const }, partial: { l: 'Partly done', s: 'watch' as const }, not_done: { l: 'Not done', s: 'neutral' as const } }

export function SessionDetail() {
  const { id } = useParams()
  const nav = useNavigate()
  const [exIdx, setExIdx] = useState(0)
  const [setNo, setSetNo] = useState('1')
  const q = useQuery({ queryKey: ['physio', 'session', id], queryFn: () => api<Session>(`/physio/sessions/${id}`) })
  return (
    <Async q={q}>{(s) => {
      const ex = s.exercises[exIdx] ?? s.exercises[0]
      const st = ex.sets.find((x) => String(x.set_no) === setNo) ?? ex.sets[0]
      const reps = st?.reps ?? []
      return (
        <div className="space-y-5">
          <BackLink to={`/physio/patients/${s.patient_id}`} label="the patient" />
          <PageTitle title={`Session · ${fmtDateTime(s.started_at)}`} subtitle={`${s.patient} · ${s.condition}`}
            actions={<><SampleDataChip /><a href={`tel:${s.phone}`}><Button variant="secondary" icon={Phone}>Call patient</Button></a><Button variant="secondary" icon={SlidersHorizontal} onClick={() => nav(`/physio/patients/${s.patient_id}/prescribe`)}>Adjust the programme</Button></>} />
          <div className="grid gap-4 sm:grid-cols-4">
            <Card className="p-4 text-center" style={{ background: `${painColor(s.pain_score)}18` }}><div className="text-[24px] font-semibold leading-8 tabular-nums" style={{ color: painColor(s.pain_score) }}>{s.pain_score ?? '—'}<span className="text-[16px] text-text3">/10</span></div><div className="text-[13px] text-text2">Pain after</div></Card>
            <Card className="p-4 text-center"><div className="text-[24px] font-semibold leading-8 tabular-nums">{s.minutes ?? '—'}<span className="text-[16px] text-text3"> min</span></div><div className="text-[13px] text-text2"><Clock className="mr-1 inline size-3.5" />Length</div></Card>
            <Card className="p-4 text-center"><div className="text-[24px] font-semibold leading-8 tabular-nums capitalize">{s.difficulty === 'ok' ? 'Just right' : s.difficulty ?? '—'}</div><div className="text-[13px] text-text2">How it felt</div></Card>
            <Card className="flex flex-col items-center justify-center gap-2 p-4">
              {s.status === 'completed' ? <StatusChip status="good">Completed</StatusChip> : <StatusChip status="critical" icon={AlertTriangle}>Ended early</StatusChip>}
              {s.high_pain && <StatusChip status="critical">High pain</StatusChip>}
            </Card>
          </div>
          <div className="flex flex-wrap gap-3">
            {s.exercises.map((e, i: number) => (
              <button key={e.programme_exercise_id} onClick={() => { setExIdx(i); setSetNo('1') }} className={clsx('flex items-center gap-3 rounded-lg border-2 bg-white p-2 pr-4 text-left cursor-pointer', i === exIdx ? 'border-physio-500' : 'border-line')}>
                <ExerciseFigure drawing={e.drawing_key} size={52} />
                <div><div className="font-semibold">{e.name}</div><div className="mt-0.5 flex items-center gap-2"><StatusChip status={exState[e.state as keyof typeof exState].s}>{exState[e.state as keyof typeof exState].l}</StatusChip><span className="text-[12.5px] text-text3">{e.sets.length}/{e.planned_sets} sets</span></div></div>
              </button>
            ))}
          </div>
          {ex.sets.length === 0 ? <Card className="p-6 text-center text-text3">Exercise not done in this session</Card> : (
            <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
              <Panel title="Angle each repetition" icon={Timer} color="physio" action={<Tabs color="physio" value={setNo} onChange={setSetNo} items={ex.sets.map((x) => ({ value: String(x.set_no), label: `Set ${x.set_no}` }))} />}>
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={reps.map((r) => ({ rep: r.rep_no, angle: r.peak_angle ?? 0, ok: r.within_limits }))} margin={{ top: 8, right: 8, left: -14, bottom: 0 }}>
                    <CartesianGrid stroke="#E4E7EC" vertical={false} />
                    <XAxis dataKey="rep" stroke="#5D6B82" fontSize={12} tickLine={false} axisLine={false} />
                    <YAxis unit="°" stroke="#5D6B82" fontSize={12} tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={{ borderRadius: 12, fontSize: 13 }} />
                    {ex.target_angle && <ReferenceLine y={ex.target_angle} stroke="#D48806" strokeDasharray="5 5" label={{ value: 'Target', fill: '#A14A07', fontSize: 12, position: 'insideTopRight' }} />}
                    <Bar dataKey="angle" name="Angle" radius={[6, 6, 0, 0]} maxBarSize={30}>{reps.map((r, i: number) => <Cell key={i} fill={r.within_limits ? '#17A05D' : '#E4E7EC'} />)}</Bar>
                  </BarChart>
                </ResponsiveContainer>
              </Panel>
              <Panel title="Left against right" icon={Timer} color="physio">
                <div className="grid grid-cols-2 gap-3">
                  {[['Left', ex.left_best], ['Right', ex.right_best]].map(([l, v]) => (
                    <div key={l as string} className="rounded-lg bg-mist p-4 text-center"><div className="text-[13px] text-text3">{l}</div><div className="text-[24px] font-semibold leading-8 tabular-nums">{v != null ? `${Math.round(v as number)}°` : '—'}</div>{v == null && <div className="text-[12px] text-text3">No measurement yet</div>}</div>
                  ))}
                </div>
                <div className="mt-3 rounded-lg bg-physio-100 p-4 text-center"><div className="text-[13px] text-physio-700">Best this session</div><div className="text-[24px] font-semibold leading-8 tabular-nums text-physio-700">{ex.best_angle != null ? `${Math.round(ex.best_angle)}°` : '—'}</div><div className="text-[12.5px] text-text3">Target {ex.target_angle ? `${Math.round(ex.target_angle)}°` : '[ANGLE]'} · {ex.not_counted} not counted</div></div>
              </Panel>
              <Card className="p-4 lg:col-span-2">
                <DataTable rows={reps} rowKey={(r) => String(r.rep_no)} columns={[
                  { key: 'n', header: 'Rep', render: (r) => <b>{r.rep_no}</b> },
                  { key: 'side', header: 'Side', render: (r) => r.side ?? '—' },
                  { key: 'a', header: 'Angle reached', render: (r) => r.peak_angle != null ? `${r.peak_angle}°` : '—' },
                  { key: 'h', header: 'Hold', render: (r) => r.hold_ms != null ? `${(r.hold_ms / 1000).toFixed(1)} s` : '—' },
                  { key: 'c', header: 'Cue given', render: (r) => r.cue_key ? <span className="rounded-md bg-physio-100 px-2 py-0.5 text-[12.5px] text-physio-700">{r.cue_key.replace('_', ' ')}</span> : '—' },
                  { key: 'ok', header: 'Counted', render: (r) => r.within_limits ? <StatusChip status="good">Counted</StatusChip> : <StatusChip status="neutral">Not counted</StatusChip> },
                ]} />
              </Card>
            </div>
          )}
          <div className="flex justify-between">
            {s.prev_id ? <Link to={`/physio/sessions/${s.prev_id}`}><Button variant="secondary" icon={ChevronLeft}>Earlier session</Button></Link> : <span />}
            {s.next_id && <Link to={`/physio/sessions/${s.next_id}`}><Button variant="secondary">Later session<ChevronRight className="size-4" /></Button></Link>}
          </div>
        </div>
      )
    }}</Async>
  )
}
