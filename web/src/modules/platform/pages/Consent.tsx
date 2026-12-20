import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Archive, Check, Pencil, Clock, Download, FileX2, Hand, Hourglass, Mic, PenTool, ShieldCheck, Timer, Trash2, UserCheck, X, type LucideIcon,
} from 'lucide-react'
import { useState } from 'react'
import { Async, Avatar, Button, Card, IconButton, DataTable, EmptyState, Field, Input, Modal, PageTitle, Panel, StatusChip, Tabs, clsx } from '../../../components/ui'
import { api, post, put } from '../../../lib/api'
import { ago, fmtDate } from '../../../lib/format'

type Req = { id: string; kind: 'delete' | 'export' | 'correct'; requested_at: string; requested_by: string; status: string; stage: string; note: string | null; patient: string; mrn: string; handled_by: string | null; completed_at: string | null }
type Consent = { id: string; purpose: string; purpose_name: string; given_by: string; method: string; given_at: string; withdrawn_at: string | null; patient: string; mrn: string; state: 'active' | 'asked_to_stop' | 'withdrawn' }
type Ret = { id: string; data_kind: string; keep_days: number | null; basis: string; label: string; updated_at: string }
type StateF = 'all' | 'active' | 'asked_to_stop' | 'withdrawn'

const LANES: { key: string; title: string; icon: LucideIcon; color: string; stages: string[] }[] = [
  { key: 'waiting', title: 'Waiting', icon: Hourglass, color: '#D48806', stages: ['waiting'] },
  { key: 'other', title: 'With an approver', icon: UserCheck, color: '#3A7CC0', stages: ['with_other', 'with_me'] },
  { key: 'done', title: 'Done', icon: Archive, color: '#17A05D', stages: ['deleted', 'done', 'refused'] },
]
const methodIcon: Record<string, LucideIcon> = { spoken: Mic, tap: Hand, signed: PenTool }

export function Consent() {
  const qc = useQueryClient()
  const [state, setState] = useState<StateF>('all')
  const reqs = useQuery({ queryKey: ['platform', 'data-requests'], queryFn: () => api<Req[]>('/platform/data-requests') })
  const cons = useQuery({ queryKey: ['platform', 'consent', state], queryFn: () => api<{ counts: Record<StateF, number>; items: Consent[]; by_purpose: { name: string; active: number; withdrawn: number }[] }>(`/platform/consent?state=${state}`) })
  const ret = useQuery({ queryKey: ['platform', 'retention'], queryFn: () => api<{ items: Ret[]; history: { id: number; occurred_at: string; by: string; after: Record<string, unknown> }[] }>('/platform/retention') })
  const decide = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: 'approve' | 'refuse' | 'take' }) => post(`/platform/data-requests/${id}`, { decision }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['platform'] }),
  })
  const [editRet, setEditRet] = useState<Ret | null>(null)

  return (
    <div className="space-y-5">
      <PageTitle title="Consent and privacy" subtitle="Requests, consent records and how long data is kept" />

      <Async q={reqs}>{(rs) => (
        <div className="grid gap-4 lg:grid-cols-3">
          {LANES.map((lane) => {
            const items = rs.filter((r) => lane.stages.includes(r.stage))
            return (
              <div key={lane.key} className="rounded-[10px] p-3" style={{ background: `${lane.color}14` }}>
                <div className="mb-3 flex items-center gap-2 px-1">
                  <span className="inline-flex size-8 items-center justify-center rounded-lg border border-line bg-white" style={{ color: lane.color }}><lane.icon className="size-4" /></span>
                  <h3 className="flex-1 text-[16px]">{lane.title}</h3><span className="rounded-md bg-white px-2 text-[13px] font-semibold">{items.length}</span>
                </div>
                <div className="space-y-2">
                  {items.length === 0 && <div className="rounded-lg border border-dashed border-strong-line p-4 text-center text-[13px] text-text3">Empty</div>}
                  {items.map((r) => (
                    <Card key={r.id} className="p-3">
                      <div className="flex items-center gap-2.5">
                        <Avatar name={r.patient} size={34} />
                        <div className="min-w-0 flex-1 leading-tight"><div className="truncate font-semibold">{r.patient}</div><div className="text-[12.5px] text-text3">{r.requested_by} · {ago(r.requested_at)}</div></div>
                        <span className={clsx('inline-flex size-8 items-center justify-center rounded-lg', r.kind === 'delete' ? 'bg-critical-bg text-critical' : 'bg-info-bg text-info')} title={r.kind}>
                          {r.kind === 'delete' ? <Trash2 className="size-4" /> : <Download className="size-4" />}</span>
                      </div>
                      <div className="mt-2 flex flex-wrap items-center gap-2">
                        <span className="rounded-md bg-mist px-2 py-0.5 text-[12.5px] font-semibold">{r.note}</span>
                        {r.stage === 'with_other' && <StatusChip status="info" icon={UserCheck}>With {r.handled_by}</StatusChip>}
                        {r.stage === 'deleted' && <StatusChip status="good" icon={FileX2}>Deleted {fmtDate(r.completed_at)}</StatusChip>}
                        {r.stage === 'refused' && <StatusChip status="neutral">Refused</StatusChip>}
                        {r.stage === 'done' && <StatusChip status="good">Done</StatusChip>}
                      </div>
                      {(r.stage === 'waiting' || r.stage === 'with_me') && (
                        <div className="mt-3 flex gap-2">
                          <Button size="sm" variant={r.kind === 'delete' ? 'danger' : 'primary'} icon={Check} onClick={() => decide.mutate({ id: r.id, decision: 'approve' })}>{r.kind === 'delete' ? 'Delete' : 'Approve'}</Button>
                          <Button size="sm" variant="secondary" icon={X} onClick={() => decide.mutate({ id: r.id, decision: 'refuse' })}>Refuse</Button>
                          {r.stage === 'waiting' && <Button size="sm" variant="ghost" onClick={() => decide.mutate({ id: r.id, decision: 'take' })}>Take it</Button>}
                        </div>
                      )}
                    </Card>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      )}</Async>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <Panel title="Consent records" icon={ShieldCheck}>
          {cons.data && <div className="mb-3"><Tabs value={state} onChange={setState} items={[
          { value: 'all', label: 'All', count: cons.data.counts.all }, { value: 'active', label: 'Active', count: cons.data.counts.active },
          { value: 'asked_to_stop', label: 'Asked to stop', count: cons.data.counts.asked_to_stop }, { value: 'withdrawn', label: 'Withdrawn', count: cons.data.counts.withdrawn }]} /></div>}
          <Async q={cons}>{(c) => (
            <>
              {state === 'all' && (
                <div className="grid gap-x-6 gap-y-2.5 sm:grid-cols-2">
                  {c.by_purpose.map((b) => {
                    const total = b.active + b.withdrawn || 1
                    return (
                      <div key={b.name}>
                        <div className="mb-1 flex items-center text-[13px]"><span className="font-medium">{b.name}</span><span className="ml-auto text-text3"><b className="text-good">{b.active}</b>{b.withdrawn > 0 && <> · <b className="text-critical">{b.withdrawn}</b></>}</span></div>
                        <div className="flex h-2.5 overflow-hidden rounded-full bg-line">
                          <div className="bg-[#17A05D]" style={{ width: `${(b.active / total) * 100}%` }} />
                          <div className="bg-[#D92D20]" style={{ width: `${(b.withdrawn / total) * 100}%` }} />
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
              <div className="mt-3 max-h-[420px] overflow-y-auto">
                <DataTable rows={c.items} rowKey={(r) => r.id} empty={<EmptyState icon={ShieldCheck} title="No records" />} columns={[
                  { key: 'p', header: 'Patient', render: (r) => <div className="flex items-center gap-2 whitespace-nowrap"><Avatar name={r.patient} size={28} /><span className="font-semibold">{r.patient}</span></div> },
                  { key: 'u', header: 'For', className: 'whitespace-nowrap', render: (r) => r.purpose_name },
                  { key: 'm', header: 'How', render: (r) => { const I = methodIcon[r.method] ?? Hand; return <span className="inline-flex items-center gap-1.5 text-[13px] text-text2"><I className="size-4" />{r.given_by === 'guardian' ? 'Guardian' : r.method}</span> } },
                  { key: 'd', header: 'Given', className: 'whitespace-nowrap', render: (r) => <span className="text-[13px] text-text2">{ago(r.given_at)}</span> },
                  { key: 's', header: 'State', render: (r) => r.state === 'active' ? <StatusChip status="good">Active</StatusChip> : r.state === 'withdrawn' ? <StatusChip status="critical">Withdrawn</StatusChip> : <StatusChip status="watch">Asked to stop</StatusChip> },
                ]} />
              </div>
            </>
          )}</Async>
        </Panel>

        <Panel title="How long we keep data" icon={Timer} color="claims">
          <Async q={ret}>{(r) => (
            <div className="space-y-2">
              {r.items.map((i) => (
                <div key={i.id} className="flex items-center gap-3 rounded-lg border border-line px-3 py-2.5">
                  <span className={clsx('inline-flex size-9 items-center justify-center rounded-lg', i.keep_days === 0 ? 'bg-good-bg text-good' : 'bg-claims-100 text-claims-700')}>
                    {i.keep_days === 0 ? <FileX2 className="size-4" /> : <Clock className="size-4" />}</span>
                  <div className="min-w-0 flex-1 leading-tight"><div className="truncate font-semibold text-[14px]">{i.data_kind}</div><div className="truncate text-[12.5px] text-text3">{i.basis}</div></div>
                  {i.keep_days === 0 ? <StatusChip status="good">Not kept</StatusChip> : <span className="shrink-0 rounded-md bg-claims-100 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-claims-700">{i.label}</span>}
                  <IconButton icon={Pencil} label="Change" onClick={() => setEditRet(i)} />
                </div>
              ))}
              {r.history.length > 0 && (
                <div className="pt-2">
                  <div className="mb-1 text-[13px] font-semibold text-text3">Past changes</div>
                  {r.history.slice(0, 4).map((h) => <div key={h.id} className="flex items-center gap-2 py-1 text-[13px]"><Avatar name={h.by ?? 'System'} size={22} /><b>{h.by}</b><span className="truncate text-text3">{Object.keys(h.after ?? {}).filter((k) => k !== 'reason')[0]}</span><span className="ml-auto text-text3">{ago(h.occurred_at)}</span></div>)}
                </div>
              )}
            </div>
          )}</Async>
        </Panel>
      </div>
      {editRet && <RetentionModal r={editRet} onClose={() => setEditRet(null)} />}
    </div>
  )
}

function RetentionModal({ r, onClose }: { r: Ret; onClose: () => void }) {
  const qc = useQueryClient()
  const [days, setDays] = useState(r.keep_days == null ? '' : String(r.keep_days))
  const [reason, setReason] = useState('')
  const save = useMutation({
    mutationFn: () => put(`/platform/retention/${r.id}`, { keep_days: days === '' ? null : Number(days), reason }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['platform', 'retention'] }); onClose() },
  })
  return (
    <Modal open onClose={onClose} title={r.data_kind} footer={<Button loading={save.isPending} disabled={!reason} onClick={() => save.mutate()}>Save</Button>}>
      <div className="space-y-4">
        <Field label="Keep for (days)" help="Leave empty to keep the [RETENTION PERIOD] placeholder. 0 means not kept."><Input inputMode="numeric" value={days} onChange={(e) => setDays(e.target.value.replace(/\D/g, ''))} /></Field>
        <Field label="Reason"><Input value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      </div>
    </Modal>
  )
}
