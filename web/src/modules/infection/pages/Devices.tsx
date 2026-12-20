import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, AlertTriangle, BookOpen, CheckCircle2, Droplets, HeartPulse, Wind, XCircle, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Async, Avatar, Button, Card, EmptyState, IconBubble, PageTitle, SampleDataChip, SourceChip, StatTile, StatusChip, Tabs, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDateTime, fmtDay } from '../../../lib/format'
import { deviceLabel} from '../lib'
import type { Devices as DevicesData } from '../types'

const devIcon: Record<string, LucideIcon> = { central_line: HeartPulse, urinary_catheter: Droplets, ventilator: Wind, other: Activity }

export function Devices() {
  const qc = useQueryClient()
  const [tab, setTab] = useState<'waiting' | 'decided'>('waiting')
  const q = useQuery({ queryKey: ['infection', 'devices'], queryFn: () => api<DevicesData>('/infection/devices') })
  const decide = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => post(`/infection/devices/${id}/decision`, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['infection'] }),
  })
  return (
    <div className="space-y-5">
      <PageTitle title="Device-associated infection candidates" subtitle="Judge each against the adopted definition"
        actions={<><SampleDataChip /><Link to="/infection/thresholds"><Button variant="secondary" icon={BookOpen}>Definitions in use</Button></Link></>} />
      <Async q={q}>{(d) => {
        const items = d.items.filter((i) => (tab === 'waiting' ? i.status === 'candidate' : i.status !== 'candidate'))
        return (
          <>
            <div className="grid gap-4 sm:grid-cols-3">
              {d.device_days.map((x, i: number) => <StatTile key={x.device_kind} icon={devIcon[x.device_kind] ?? Activity} color={(['infection', 'eldercare', 'reports'] as const)[i % 3]} label={`${deviceLabel[x.device_kind]} days`} value={x.days} />)}
            </div>
            <Tabs color="infection" value={tab} onChange={setTab} items={[{ value: 'waiting', label: 'Waiting', count: d.counts.waiting }, { value: 'decided', label: 'Decided', count: d.counts.decided }]} />
            {items.length === 0 && <EmptyState icon={CheckCircle2} color="physio" title="Nothing waiting" hint="Every candidate has a decision." />}
            <div className="grid gap-4 lg:grid-cols-2">
              {items.map((c) => {
                const I = devIcon[c.device_kind] ?? Activity
                return (
                  <Card key={c.id} className="p-5" accent={c.status === 'candidate' ? 'infection' : undefined}>
                    <div className="flex items-start gap-3">
                      <IconBubble icon={I} color="infection" size="lg" solid />
                      <div className="min-w-0 flex-1">
                        <div className="text-[15px] font-semibold">{deviceLabel[c.device_kind]}</div>
                        <div className="flex items-center gap-2 text-[13px] text-text3"><Avatar name={c.patient} size={20} />{c.patient} · {c.ward} · Bed {c.evidence.bed}</div>
                      </div>
                      <div className="rounded-lg bg-infection-100 px-3 py-1.5 text-center"><div className="text-[19px] font-semibold leading-7 text-infection-700">{c.days_in_place}</div><div className="text-[11.5px] text-text3">days in place</div></div>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center gap-2 text-[13px]">
                      <StatusChip status="info">{c.definition} · v{c.version_no}</StatusChip>
                      {c.organism && <span className="italic text-text2">{c.organism}</span>}
                      {c.collected_at && <span className="text-text3">· {c.sample_type}, {fmtDay(c.collected_at)}</span>}
                    </div>
                    <div className="mt-3 space-y-1.5">
                      {c.evidence.items.map((e, i: number) => (
                        <div key={i} className={clsx('flex items-center gap-2 rounded-lg px-3 py-2', e.check ? 'bg-watch-bg' : 'bg-mist')}>
                          {e.check ? <AlertTriangle className="size-4 shrink-0 text-watch" /> : <CheckCircle2 className="size-4 shrink-0 text-good" />}
                          <span className="flex-1 text-[13.5px]">{e.label}</span>
                          {e.check && <StatusChip status="watch">Check this</StatusChip>}
                          <SourceChip>{e.source}</SourceChip>
                        </div>
                      ))}
                    </div>
                    {c.status === 'candidate' ? (
                      <div className="mt-4 grid grid-cols-2 gap-2">
                        <Button variant="secondary" icon={CheckCircle2} loading={decide.isPending && decide.variables?.id === c.id && decide.variables?.status === 'meets_definition'} onClick={() => decide.mutate({ id: c.id, status: 'meets_definition' })}>Meets the definition</Button>
                        <Button variant="secondary" icon={XCircle} loading={decide.isPending && decide.variables?.id === c.id && decide.variables?.status === 'does_not_meet'} onClick={() => decide.mutate({ id: c.id, status: 'does_not_meet' })}>Does not meet it</Button>
                      </div>
                    ) : (
                      <div className={clsx('mt-4 flex items-center gap-2 rounded-lg px-3 py-2.5 text-[13.5px]', c.status === 'meets_definition' ? 'bg-critical-bg text-critical' : 'bg-good-bg text-good')}>
                        {c.status === 'meets_definition' ? <AlertTriangle className="size-4" /> : <CheckCircle2 className="size-4" />}
                        <b>{c.status === 'meets_definition' ? 'Meets the definition' : 'Does not meet the definition'}</b>
                        <span className="ml-auto text-text2">{c.decided_by} · {fmtDateTime(c.decided_at)}</span>
                      </div>
                    )}
                  </Card>
                )
              })}
            </div>
          </>
        )
      }}</Async>
    </div>
  )
}
