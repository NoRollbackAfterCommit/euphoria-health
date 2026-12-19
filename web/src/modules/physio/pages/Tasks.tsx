import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, Check, CheckCircle2, Phone, PhoneOff, SlidersHorizontal, TrendingUp } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Avatar, Button, Card, Chip, EmptyState, PageTitle, Panel, SampleDataChip, SourceChip, StatusChip, Tabs, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { ago, fmtDateTime } from '../../../lib/format'
import { dayShort, flagMeta, painColor, taskMeta } from '../lib'

export function Tasks() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const [status, setStatus] = useState<'open' | 'closed'>('open')
  const [reason, setReason] = useState('')
  const [sel, setSel] = useState<string | null>(null)
  const q = useQuery({ queryKey: ['physio', 'tasks', status, reason], queryFn: () => api<any>(`/physio/tasks?status=${status}${reason ? `&reason=${reason}` : ''}`) })
  const seen = useMutation({ mutationFn: (id: string) => post(`/physio/tasks/${id}/seen`, {}), onSuccess: () => { setSel(null); qc.invalidateQueries({ queryKey: ['physio'] }) } })
  return (
    <div className="space-y-5">
      <PageTitle title="Tasks" subtitle="What needs a physiotherapist" actions={<SampleDataChip />} />
      <Async q={q}>{(d) => {
        const t = d.items.find((x: any) => x.id === sel) ?? d.items[0]
        return (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <Tabs color="physio" value={status} onChange={(v) => { setStatus(v); setSel(null) }} items={[{ value: 'open', label: 'Open', count: status === 'open' ? d.items.length : undefined }, { value: 'closed', label: 'Closed', count: d.closed_count }]} />
              <Chip color="physio" active={!reason} onClick={() => setReason('')}>All reasons</Chip>
              {['high_pain', 'range_drop', 'missed_sessions'].map((k) => <Chip key={k} color="physio" icon={flagMeta[k].icon} active={reason === k} onClick={() => setReason(k)}>{flagMeta[k].label} {d.counts[k] ?? 0}</Chip>)}
            </div>
            {!t ? <Card><EmptyState icon={CheckCircle2} color="physio" title={status === 'open' ? 'No tasks open' : 'No closed tasks'} /></Card> : (
              <div className="grid gap-5 lg:grid-cols-[360px_1fr]">
                <div className="space-y-2">
                  {d.items.map((x: any) => {
                    const m = taskMeta(x.kind)
                    return (
                      <button key={x.id} onClick={() => setSel(x.id)} className={clsx('flex w-full items-center gap-3 rounded-2xl border-2 bg-white p-3 text-left cursor-pointer', t.id === x.id ? 'border-physio-500' : 'border-line')}>
                        <span className="inline-flex size-10 items-center justify-center rounded-xl text-white" style={{ background: m.hex }}><m.icon className="size-5" /></span>
                        <div className="min-w-0 flex-1"><div className="font-semibold truncate">{x.patient}</div><div className="text-[12.5px] text-text3 truncate">{x.detail}</div></div>
                        <span className="text-[12px] text-text3">{ago(x.created_at)}</span>
                      </button>
                    )
                  })}
                </div>
                <div className="space-y-4">
                  <Card className="p-5" accent="physio">
                    <div className="flex flex-wrap items-center gap-3">
                      <Avatar name={t.patient} size={48} />
                      <div className="flex-1"><div className="font-heading text-[20px]">{t.patient}</div><div className="text-[13px] text-text3">{t.condition} · {t.phone}</div></div>
                      <StatusChip status={(taskMeta(t.kind)).status} icon={(taskMeta(t.kind)).icon}>{(taskMeta(t.kind)).label}</StatusChip>
                    </div>
                    <div className="mt-4 space-y-2">{t.evidence.map((e: any, i: number) => <div key={i} className="flex items-center gap-2 rounded-xl bg-mist px-3 py-2"><span className="flex-1 font-medium">{e.label}</span><SourceChip>{e.source}</SourceChip></div>)}</div>
                    {status === 'open' ? (
                      <div className="mt-4 grid gap-2 sm:grid-cols-3">
                        <a href={`tel:${t.phone}`}><Button variant="secondary" icon={Phone} className="w-full">Call the patient</Button></a>
                        <Button variant="secondary" icon={SlidersHorizontal} onClick={() => nav(`/physio/patients/${t.patient_id}/prescribe`)}>Adjust the programme</Button>
                        <Button className="bg-physio-500 hover:bg-physio-700 shadow-none" icon={Check} loading={seen.isPending} onClick={() => seen.mutate(t.id)}>Mark as seen</Button>
                      </div>
                    ) : <div className="mt-4 rounded-xl bg-good-bg px-3 py-2.5 text-[14px] text-good"><b>Closed by {t.closed_by}</b> · {fmtDateTime(t.closed_at)} · {t.outcome}</div>}
                  </Card>
                  <div className="grid gap-4 md:grid-cols-2">
                    <Panel title="Last four sessions" icon={Activity} color="physio" action={<Button size="sm" variant="ghost" icon={TrendingUp} onClick={() => nav(`/physio/patients/${t.patient_id}`)}>Progress</Button>} bodyClass="space-y-2">
                      {t.last_sessions.map((s: any) => (
                        <button key={s.id} onClick={() => nav(`/physio/sessions/${s.id}`)} className="flex w-full items-center gap-3 rounded-xl border border-line px-3 py-2 text-left hover:bg-mist cursor-pointer">
                          <span className="inline-flex size-9 items-center justify-center rounded-lg font-heading text-white" style={{ background: painColor(s.pain_score) }}>{s.pain_score}</span>
                          <span className="flex-1 text-[14px]">{dayShort(s.started_at)}</span>
                          {s.status === 'completed' ? <StatusChip status="good">Completed</StatusChip> : <StatusChip status="critical">Ended early</StatusChip>}
                        </button>
                      ))}
                    </Panel>
                    <Panel title="Calls" icon={Phone} color="physio"><EmptyState icon={PhoneOff} color="physio" title="No calls yet" /></Panel>
                  </div>
                </div>
              </div>
            )}
          </>
        )
      }}</Async>
    </div>
  )
}
