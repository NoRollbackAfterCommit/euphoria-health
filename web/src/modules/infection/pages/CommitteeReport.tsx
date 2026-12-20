import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Clock, Database, FileDown, FileText, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Donut } from '../../../components/charts'
import { Async, Button, Card, PageTitle, Panel, ProgressRing, SampleDataChip, Select, SourceChip, StatusChip, clsx, MetaChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDateTime } from '../../../lib/format'
import type { CommitteeReport as Report, FileExport } from '../types'

const secMeta: Record<string, { label: string; status: 'good' | 'info' | 'watch'; icon: typeof CheckCircle2 }> = {
  approved: { label: 'Approved', status: 'good', icon: ShieldCheck }, ready: { label: 'Ready', status: 'info', icon: CheckCircle2 }, waiting: { label: 'Waiting', status: 'watch', icon: Clock },
}

export function CommitteeReport() {
  const qc = useQueryClient()
  const [month, setMonth] = useState('')
  const q = useQuery({ queryKey: ['infection', 'report', month], queryFn: () => api<Report>(`/infection/report${month ? `?month=${month}` : ''}`) })
  const approve = useMutation({ mutationFn: (k: string) => post(`/infection/report/sections/${k}/approve`), onSuccess: () => qc.invalidateQueries({ queryKey: ['infection', 'report'] }) })
  const exp = useMutation({ mutationFn: (format: string) => post<FileExport>('/infection/report/export', { format }) })
  const fin = useMutation({ mutationFn: () => post('/infection/report/finalise'), onSuccess: () => qc.invalidateQueries({ queryKey: ['infection', 'report'] }) })
  return (
    <Async q={q}>{(d) => (
      <div className="space-y-5">
        <PageTitle title="Committee report" subtitle={new Date(d.month).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' })}
          actions={<><SampleDataChip />
            <Select className="max-w-[190px]" value={month} onChange={(e) => setMonth(e.target.value)}>{d.months.map((m) => <option key={m.month} value={m.month.slice(0, 7)}>{new Date(m.month).toLocaleDateString('en-IN', { month: 'short', year: 'numeric' })} · {m.status}</option>)}</Select>
            <Button variant="secondary" icon={Database} onClick={() => exp.mutate('whonet')}>Export for WHONET</Button>
            <Button icon={FileDown} onClick={() => exp.mutate('pdf')}>Export {d.status === 'draft' ? 'draft' : 'report'}</Button></>} />
        {exp.data && <Card className="bg-good-bg px-5 py-3 text-[14px] text-good"><b>Exported:</b> {exp.data.file}</Card>}
        <div className="grid gap-5 lg:grid-cols-[340px_1fr]">
          <div className="space-y-4">
            <Card className="flex items-center gap-4 p-5">
              <ProgressRing value={d.ready} max={d.total} size={84} stroke={9} color="#D92D20" label={<span className="text-[19px] font-semibold leading-7">{d.ready}/{d.total}</span>} />
              <div><div className="text-[15px] font-semibold">Sections ready</div>{d.status === 'draft' ? <StatusChip status="watch">Draft</StatusChip> : <StatusChip status="good">Final</StatusChip>}</div>
            </Card>
            <Panel title="Sections" icon={FileText} color="infection" bodyClass="space-y-2">
              {d.sections.map((s) => {
                const m = secMeta[s.status]
                return (
                  <div key={s.key} className="rounded-lg border border-line p-3">
                    <div className="flex items-center gap-2"><span className="flex-1 font-semibold">{s.title}</span><MetaChip m={m} /></div>
                    <div className="mt-2 flex items-center gap-2"><SourceChip>{s.source}</SourceChip>
                      {s.status !== 'approved' && d.status === 'draft' && <Button size="sm" variant="ghost" className="ml-auto" loading={approve.isPending && approve.variables === s.key} onClick={() => approve.mutate(s.key)}>Approve</Button>}</div>
                  </div>
                )
              })}
            </Panel>
            {d.status === 'draft' ? (
              <Button className="w-full" size="lg" icon={ShieldCheck} disabled={!d.can_finalise} loading={fin.isPending} onClick={() => fin.mutate()}>{d.can_finalise ? 'Final approval' : 'Final approval opens when all are ready'}</Button>
            ) : <Card className="bg-good-bg px-4 py-3 text-[14px] text-good"><b>Final</b> · {fmtDateTime(d.finalised_at)}</Card>}
          </div>
          <Card className="p-8 shadow-[0_20px_40px_-24px_rgba(14,22,51,.35)]">
            <div className="flex items-center gap-3 border-b border-line pb-4">
              <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-subtle text-text2"><FileText className="size-5" /></span>
              <div className="flex-1"><div className="text-[19px] font-semibold leading-7">Infection control committee</div><div className="text-[13px] text-text3">Meghna Hospital, Kolkata · {new Date(d.month).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' })}</div></div>
              {d.status === 'draft' && <span className="rotate-[-8deg] rounded-lg border-2 border-watch px-3 py-1 font-semibold text-watch">DRAFT</span>}
            </div>
            <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">
              {[['Positive cultures', d.figures.positives, '#D92D20'], ['Clusters flagged', d.figures.clusters, '#D48806'], ['Device infections', d.figures.dai_confirmed, '#7A5AC8'], ['Patient-days', d.figures.patient_days, '#3A7CC0']].map(([l, v, c]) => (
                <div key={l as string} className="rounded-lg p-3" style={{ background: `${c}18` }}><div className="text-[24px] font-semibold leading-8 tabular-nums" style={{ color: c as string }}>{v as number}</div><div className="text-[12.5px] text-text2">{l}</div></div>
              ))}
            </div>
            <div className="mt-6 grid gap-6 md:grid-cols-2">
              <div><h3 className="mb-2 text-[15px]">Organisms this month</h3>{d.by_organism.length ? <Donut data={d.by_organism.map((o) => ({ name: o.name, value: o.n }))} height={160} center={d.by_organism.reduce((a: number, o) => a + o.n, 0)} /> : <p className="text-text3">None yet</p>}</div>
              <div className="space-y-2.5">
                {d.sections.map((s, i: number) => (
                  <div key={s.key} className={clsx('rounded-lg p-3', s.status === 'waiting' ? 'border-2 border-dashed border-watch/50 bg-watch-bg/40' : 'bg-mist')}>
                    <div className="text-[13px] font-semibold">{i + 1}. {s.title}</div>
                    <div className="mt-1.5 space-y-1">{[80, 64, 72].map((w, j) => <div key={j} className="h-2 rounded bg-line" style={{ width: `${w - i * 3}%` }} />)}</div>
                  </div>
                ))}
              </div>
            </div>
          </Card>
        </div>
      </div>
    )}</Async>
  )
}
