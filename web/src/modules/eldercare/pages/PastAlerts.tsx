import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Clock, History, Lightbulb, Timer } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Button, Card, EmptyState, PageTitle, SampleDataChip, Tabs, MetaChip } from '../../../components/ui'
import { Donut } from '../../../components/charts'
import { api, post } from '../../../lib/api'
import { fmtDateTime } from '../../../lib/format'
import { alertKind, verdictMeta } from '../lib'
import type { PastAlerts as PastAlertsData } from '../types'

type V = 'unmarked' | 'real' | 'false' | 'unknown' | 'all'

export function PastAlerts() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const [v, setV] = useState<V>('all')
  const q = useQuery({ queryKey: ['eldercare', 'past', v], queryFn: () => api<PastAlertsData>(`/eldercare/alerts?verdict=${v}`) })
  const mark = useMutation({ mutationFn: (b: { id: string; outcome: string }) => post(`/eldercare/alerts/${b.id}/verdict`, { outcome: b.outcome }), onSuccess: () => qc.invalidateQueries({ queryKey: ['eldercare', 'past'] }) })
  return (
    <div className="space-y-5">
      <PageTitle title="Review past alerts" subtitle="Last 60 days. Mark each one so limits can be tuned." actions={<SampleDataChip />} />
      <Async q={q}>{(d) => {
        const total = Object.values(d.counts as Record<string, number>).reduce((a, b) => a + b, 0)
        return (
          <>
            <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
              <Card className="p-5">
                <Donut height={170} center={<div className="text-center"><div className="font-heading text-[26px]">{total}</div><div className="text-[12px] text-text3">closed</div></div>}
                  data={(['real', 'false', 'unknown', 'unmarked'] as const).map((k) => ({ name: verdictMeta[k].label, value: d.counts[k], color: verdictMeta[k].hex }))} />
              </Card>
              {d.pattern ? (
                <Card className="overflow-hidden">
                  <div className="flex items-center gap-3 p-4 text-white" style={{ background: 'linear-gradient(135deg,#F59E0B,#FB923C)' }}>
                    <span className="inline-flex size-10 items-center justify-center rounded-xl bg-white/25"><Lightbulb className="size-5" /></span>
                    <div className="font-heading text-[16px]">A pattern to look at</div>
                  </div>
                  <div className="space-y-3 p-4 text-[14px]">
                    <p><b>{d.pattern.count} false alarms</b> for <b>{d.pattern.kind.toLowerCase()}</b> {d.pattern.resident ? `at ${d.pattern.resident}'s home` : `across ${d.pattern.homes} homes`}.</p>
                    <Button size="sm" variant="secondary" icon={ArrowRight} onClick={() => nav(`/eldercare/homes/${d.pattern!.home_id}/routine`)}>Review the limits</Button>
                  </div>
                </Card>
              ) : <Card className="p-5"><EmptyState icon={Lightbulb} color="eldercare" title="No pattern found" /></Card>}
            </div>
            <Tabs color="eldercare" value={v} onChange={setV} items={[
              { value: 'all', label: 'All', count: total },
              { value: 'unmarked', label: 'Not marked', count: d.counts.unmarked },
              { value: 'real', label: 'Real', count: d.counts.real },
              { value: 'false', label: 'False alarm', count: d.counts.false },
              { value: 'unknown', label: 'Could not confirm', count: d.counts.unknown },
            ]} />
            {!d.items.length ? <Card><EmptyState icon={History} color="eldercare" title="No alerts here" /></Card> : (
              <div className="space-y-2.5">
                {d.items.map((a) => {
                  const k = alertKind(a.kind)
                  const m = verdictMeta[a.verdict]
                  return (
                    <Card key={a.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                      <span className="inline-flex size-11 items-center justify-center rounded-xl text-white" style={{ background: k.hex }}><k.icon className="size-5" /></span>
                      <button className="min-w-[200px] flex-1 cursor-pointer text-left" onClick={() => nav(`/eldercare/alerts/${a.id}`)}>
                        <div className="font-semibold">{k.label} · {a.resident}</div>
                        <div className="flex flex-wrap items-center gap-3 text-[13px] text-text3">
                          <span className="inline-flex items-center gap-1"><Clock className="size-3.5" />{fmtDateTime(a.raised_at)}</span>
                          {a.answer_minutes != null && <span className="inline-flex items-center gap-1"><Timer className="size-3.5" />Answered in {a.answer_minutes} min</span>}
                          {a.closed_by && <span>Closed by {a.closed_by}</span>}
                        </div>
                      </button>
                      {a.verdict === 'unmarked' ? (
                        <div className="flex flex-wrap gap-1.5">
                          {(['real', 'false', 'unknown'] as const).map((o) => (
                            <Button key={o} size="sm" variant="secondary" icon={verdictMeta[o].icon} loading={mark.isPending && mark.variables?.id === a.id && mark.variables?.outcome === o} onClick={() => mark.mutate({ id: a.id, outcome: o })}>{verdictMeta[o].label}</Button>
                          ))}
                        </div>
                      ) : <MetaChip m={m} />}
                    </Card>
                  )
                })}
              </div>
            )}
          </>
        )
      }}</Async>
    </div>
  )
}
