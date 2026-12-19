import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, CircleHelp, PhoneCall, PhoneOutgoing, Plug, Siren, UserPlus, Wifi, WifiOff } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Avatar, Button, Card, DataTable, PageTitle, StatusChip, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtTime } from '../../../lib/format'
import { CALL_STATE, CallStateChip, LangChip, ConditionIcon, type Patient } from '../lib'

type Row = {
  call_id: string; due_at: string; day: number; channel: string; state: string; attempts: number; last_attempt_at: string | null
  result: string | null; task_id: string | null; enrolment_id: string; language: string; condition: string; patient: Patient
}
type Res = { counts: Record<string, number>; items: Row[]; line: { connected: boolean } }
const ORDER = ['on_call', 'to_call', 'retry', 'reached', 'moved_to_whatsapp', 'no_answer', 'failed']

export function TodaysCalls() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const [state, setState] = useState('all')
  const [today] = useState(() => new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' }))
  const q = useQuery({ queryKey: ['aftercare', 'calls'], queryFn: () => api<Res>('/aftercare/calls/today') })
  const callNow = useMutation({ mutationFn: (id: string) => post(`/aftercare/calls/${id}/call-now`), onSuccess: () => qc.invalidateQueries({ queryKey: ['aftercare', 'calls'] }) })
  return (
    <div className="space-y-5">
      <PageTitle title="Today's calls" subtitle={today}
        actions={<Button variant="secondary" icon={UserPlus} onClick={() => nav('/aftercare/enrol')}>Enrol a patient</Button>} />
      <Async q={q}>{(d) => (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
            <Tile active={state === 'all'} onClick={() => setState('all')} hex="#EC4899" icon={PhoneCall} label="All calls" value={d.counts.all} />
            {ORDER.map((s) => {
              const m = CALL_STATE[s]
              return <Tile key={s} active={state === s} onClick={() => setState(s)} hex={m.hex} icon={m.icon} label={m.label} value={d.counts[s] ?? 0} />
            })}
          </div>
          <Card className={clsx('flex items-center gap-3 px-4 py-3', d.line.connected ? 'bg-good-bg' : 'bg-critical-bg')}>
            {d.line.connected ? <Wifi className="size-5 text-good" /> : <WifiOff className="size-5 text-critical" />}
            <b className="text-[14px]">{d.line.connected ? 'Telephone line connected' : 'Telephone line not connected'}</b>
            <span className="text-[13px] text-text2">{d.line.connected ? 'Calls go out on time' : 'Calls are dialled by hand until it is fixed'}</span>
            {!d.line.connected && <Button size="sm" variant="secondary" icon={Plug} className="ml-auto" onClick={() => nav('/aftercare/settings')}>Fix the line</Button>}
          </Card>
          <Card className="p-2">
            <DataTable rowKey={(r) => r.call_id} rows={d.items.filter((i) => state === 'all' || i.state === state)}
              onRowClick={(r) => nav(r.task_id ? `/aftercare/task/${r.task_id}` : `/aftercare/patient/${r.enrolment_id}`)}
              columns={[
                { key: 't', header: 'Time', render: (r) => <span className="font-heading text-[16px] tabular-nums">{fmtTime(r.due_at)}</span> },
                { key: 'p', header: 'Patient', render: (r) => (
                  <div className="flex items-center gap-2.5"><Avatar name={r.patient.name} size={32} /><div><div className="font-semibold">{r.patient.name}</div>
                    <div className="flex items-center gap-1 text-[12.5px] text-text3"><ConditionIcon condition={r.condition} className="size-3.5" />{r.condition}</div></div></div>
                ) },
                { key: 'd', header: 'Call', render: (r) => <span className="inline-flex h-7 items-center rounded-full bg-[#FDE7F3] px-2.5 text-[12.5px] font-bold text-[#be185d]">Day {r.day}</span> },
                { key: 'l', header: '', render: (r) => <LangChip lang={r.language} /> },
                { key: 's', header: 'State', render: (r) => (
                  <div className="flex items-center gap-2"><CallStateChip state={r.state} />{r.attempts > 1 && <span className="text-[12px] text-text3">×{r.attempts}</span>}</div>
                ) },
                { key: 'r', header: 'Result', render: (r) => r.result === 'red_flag' ? <StatusChip status="critical" icon={Siren}>Red flag</StatusChip>
                  : r.result === 'unclear' ? <StatusChip status="watch" icon={CircleHelp}>Unclear reply</StatusChip>
                  : r.result === 'routine' ? <StatusChip status="info" icon={PhoneCall}>Needs a person</StatusChip>
                  : r.result === 'all_well' ? <StatusChip status="good" icon={CheckCircle2}>All well</StatusChip> : <span className="text-text3">—</span> },
                { key: 'a', header: '', className: 'text-right', render: (r) => r.task_id
                  ? <Button size="sm" variant="secondary" onClick={(e) => { e.stopPropagation(); nav(`/aftercare/task/${r.task_id}`) }}>Open task</Button>
                  : ['to_call', 'retry', 'no_answer'].includes(r.state)
                    ? <Button size="sm" icon={PhoneOutgoing} loading={callNow.isPending && callNow.variables === r.call_id} className="!bg-[#EC4899]"
                        onClick={(e) => { e.stopPropagation(); callNow.mutate(r.call_id) }}>Call now</Button> : null },
              ]} />
          </Card>
        </>
      )}</Async>
    </div>
  )
}

function Tile({ active, onClick, hex, icon: Icon, label, value }: { active: boolean; onClick: () => void; hex: string; icon: typeof PhoneCall; label: string; value: number }) {
  return (
    <button type="button" onClick={onClick}
      className={clsx('flex cursor-pointer flex-col items-start gap-1 rounded-2xl border-2 p-3 text-left transition', active ? 'text-white shadow-md' : 'border-line bg-white hover:border-strong-line')}
      style={active ? { background: hex, borderColor: hex } : undefined}>
      <span className="inline-flex size-8 items-center justify-center rounded-xl" style={active ? { background: 'rgba(255,255,255,.25)' } : { background: `${hex}1F`, color: hex }}><Icon className="size-4" /></span>
      <span className="font-heading text-[22px] leading-7">{value}</span>
      <span className={clsx('text-[12px] leading-4', active ? 'text-white/90' : 'text-text3')}>{label}</span>
    </button>
  )
}
