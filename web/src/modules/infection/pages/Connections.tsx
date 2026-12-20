import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, FlaskConical, Hospital, Pill, RefreshCw, ScrollText, XCircle, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { Async, Button, Card, DataTable, IconBubble, Modal, PageTitle, Panel, SampleDataChip, StatusChip, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDateTime, fmtTime, fmtDay } from '../../../lib/format'
import type { Connections as ConnectionsData, DataConnection } from '../types'

const feedIcon: Record<string, LucideIcon> = { his: Hospital, lab: FlaskConical, pharmacy: Pill }
const feedColor = { his: 'platform', lab: 'reports', pharmacy: 'claims' } as const

export function Connections() {
  const qc = useQueryClient()
  const [log, setLog] = useState<DataConnection | null>(null)
  const q = useQuery({ queryKey: ['infection', 'connections'], queryFn: () => api<ConnectionsData>('/infection/connections') })
  const rerun = useMutation({ mutationFn: (id: string) => post(`/infection/connections/${id}/rerun`), onSuccess: () => qc.invalidateQueries({ queryKey: ['infection'] }) })
  return (
    <div className="space-y-5">
      <PageTitle title="Data connections" subtitle="Three nightly imports at 02:00" actions={<SampleDataChip />} />
      <Async q={q}>{(d) => (
        <>
          <div className="grid gap-4 lg:grid-cols-3">
            {d.connections.map((c) => {
              const failed = c.last_run?.status === 'failed'
              return (
                <Card key={c.id} className={clsx('p-5', failed && 'border-2 border-critical/40')}>
                  <div className="flex items-start gap-3">
                    <IconBubble icon={feedIcon[c.feed]} color={feedColor[c.feed as keyof typeof feedColor]} size="lg" solid />
                    <div className="min-w-0 flex-1"><div className="font-semibold text-[16px] leading-5">{c.name}</div><div className="text-[12.5px] text-text3 uppercase">{c.method.replace('_', ' ')}</div></div>
                  </div>
                  <div className="mt-4 flex items-end gap-3">
                    <div><div className="text-[24px] font-semibold leading-8 tabular-nums">{c.last_run?.rows_read ?? 0}</div><div className="text-[12.5px] text-text3">rows last night</div></div>
                    <div className="ml-auto">{failed ? <StatusChip status="critical" icon={XCircle}>Failed</StatusChip> : <StatusChip status="good">Imported</StatusChip>}</div>
                  </div>
                  <div className="mt-3 flex gap-1">{[...c.runs].reverse().map((r) => <span key={r.id} title={`${fmtDay(r.started_at)}: ${r.status}`} className="h-6 flex-1 rounded-md" style={{ background: r.status === 'ok' ? '#17A05D' : '#D92D20' }} />)}</div>
                  <div className="mt-1 text-[12px] text-text3">Last 8 nights · {fmtTime(c.last_run?.finished_at)}</div>
                  {failed && (
                    <div className="mt-4 rounded-lg bg-critical-bg p-3">
                      <div className="text-[13.5px] font-semibold text-critical">{c.last_error}</div>
                      <ol className="mt-2 space-y-1.5">{d.fix_steps.map((s: string, i: number) => <li key={s} className="flex items-center gap-2 text-[13px]"><span className="inline-flex size-5 shrink-0 items-center justify-center rounded-full bg-white text-[11px] font-semibold text-critical">{i + 1}</span>{s}</li>)}</ol>
                    </div>
                  )}
                  <div className="mt-4 flex gap-2">
                    <Button variant="secondary" size="sm" icon={ScrollText} onClick={() => setLog(c)}>Import log</Button>
                    {failed && <Button size="sm" icon={RefreshCw} className="ml-auto" loading={rerun.isPending} onClick={() => rerun.mutate(c.id)}>Run again</Button>}
                  </div>
                </Card>
              )
            })}
          </div>
          <Panel title="Nights" icon={CheckCircle2} color="infection">
            <div className="grid gap-2 sm:grid-cols-4 lg:grid-cols-8">
              {d.nights.map((n) => (
                <div key={n.night} className={clsx('rounded-lg p-2.5 text-center', n.all_ok ? 'bg-good-bg' : 'bg-critical-bg')}>
                  <div className="text-[12px] text-text3">{fmtDay(n.night)}</div>
                  {n.all_ok ? <CheckCircle2 className="mx-auto my-1 size-5 text-good" /> : <XCircle className="mx-auto my-1 size-5 text-critical" />}
                  <div className={clsx('text-[12px] font-semibold', n.all_ok ? 'text-good' : 'text-critical')}>{n.all_ok ? 'All imported' : `${n.feeds.find((f) => f.status !== 'ok')?.feed} failed`}</div>
                </div>
              ))}
            </div>
          </Panel>
          <Modal open={!!log} onClose={() => setLog(null)} title={log?.name ?? ''} wide>
            {log && <DataTable rows={log.runs} rowKey={(r) => r.id} columns={[
              { key: 's', header: 'Started', render: (r) => fmtDateTime(r.started_at) },
              { key: 'r', header: 'Rows', render: (r) => r.rows_read },
              { key: 'st', header: 'State', render: (r) => r.status === 'ok' ? <StatusChip status="good">Imported</StatusChip> : <StatusChip status="critical">Failed</StatusChip> },
              { key: 'e', header: 'Error', render: (r) => <span className="text-[13px] text-text2">{r.error ?? '—'}</span> },
            ]} />}
          </Modal>
        </>
      )}</Async>
    </div>
  )
}
