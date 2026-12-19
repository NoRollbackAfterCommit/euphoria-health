import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, ArrowUpRight, Bed, CheckCircle2, Clock, FileText, Inbox, ShieldCheck, User, UserCheck, Users, type LucideIcon } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  ApprovalBar, Async, Button, Card, DocumentPreview, EmptyState, Field, LocalAIBadge, Modal, PageTitle, SourceChip, StatusChip, Tabs, Textarea, clsx,
} from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { IfCan, useAuth } from '../../../lib/auth'
import { ago, fmtDateTime } from '../../../lib/format'
import { moduleTheme } from '../../theme'
import { ModuleIcon, WaitChip, asModule, moduleBase, type Counts, type Task } from '../lib'

type Field_ = { id: string; label: string; value: string; confidence: number; needs_check: boolean; line: number | null; page_no: number; source: string }
type Detail = Task & {
  fields: Field_[]; document: { doc_type: string; page_count: number; uploaded_by: string; received_at: string } | null
  history: { decision: string; reason: string | null; decided_at: string; by: string }[]; role_label: string
}

type Filter = 'all' | 'mine' | 'role' | 'urgent'

export function MyTasks() {
  const [filter, setFilter] = useState<Filter>('all')
  const [params, setParams] = useSearchParams()
  const list = useQuery({ queryKey: ['platform', 'tasks', filter], queryFn: () => api<{ counts: Counts; items: Task[] }>(`/platform/tasks?filter=${filter}`) })
  const selected = params.get('id') ?? (list.data?.items.find((t) => t.subject_table === 'core.extraction') ?? list.data?.items[0])?.id

  return (
    <div>
      <PageTitle title="My tasks" subtitle="Every module, oldest wait first" actions={list.data && (
        <Tabs value={filter} onChange={setFilter} items={[
          { value: 'all', label: 'All', count: list.data.counts.all }, { value: 'mine', label: 'Mine', count: list.data.counts.mine, icon: UserCheck },
          { value: 'role', label: 'My role', count: list.data.counts.role, icon: Users }, { value: 'urgent', label: 'Urgent', count: list.data.counts.urgent, icon: AlertTriangle }]} />
      )} />
      <Async q={list}>{(d) => d.items.length === 0 ? <Card><EmptyState icon={CheckCircle2} title="All clear" hint="Nothing is waiting for you here." /></Card> : (
        <div className="grid gap-5 lg:grid-cols-[400px_minmax(0,1fr)]">
          <div className="space-y-2 lg:max-h-[calc(100vh-220px)] lg:overflow-y-auto lg:pr-1">
            {d.items.map((t) => (
              <button key={t.id} onClick={() => setParams({ id: t.id })}
                className={clsx('flex w-full cursor-pointer items-center gap-3 rounded-2xl border bg-white px-3 py-3 text-left transition',
                  selected === t.id ? 'border-cobalt ring-2 ring-cobalt/15' : 'border-line hover:border-strong-line')}>
                <ModuleIcon module={t.module} size={40} />
                <div className="min-w-0 flex-1">
                  <div className="truncate font-semibold text-[14.5px]">{t.title}</div>
                  <div className="mt-1 flex items-center gap-2"><WaitChip t={t} /><span className="truncate text-[12.5px] text-text3">{t.patient ?? t.place}</span></div>
                </div>
              </button>
            ))}
          </div>
          {selected ? <TaskDetail id={selected} onDone={() => { setParams({}); }} /> : null}
        </div>
      )}</Async>
    </div>
  )
}

function Fact({ icon: I, label, value, color }: { icon: LucideIcon; label: string; value: React.ReactNode; color: string }) {
  return (
    <div className="flex items-center gap-2.5 rounded-2xl bg-mist px-3 py-2.5">
      <span className="inline-flex size-8 items-center justify-center rounded-xl text-white" style={{ background: color }}><I className="size-4" /></span>
      <div className="min-w-0 leading-tight"><div className="text-[12px] text-text3">{label}</div><div className="truncate text-[14px] font-semibold">{value}</div></div>
    </div>
  )
}

function TaskDetail({ id, onDone }: { id: string; onDone: () => void }) {
  const { me } = useAuth()
  const qc = useQueryClient()
  const nav = useNavigate()
  const q = useQuery({ queryKey: ['platform', 'task', id], queryFn: () => api<Detail>(`/platform/tasks/${id}`) })
  const [hl, setHl] = useState<number | undefined>()
  const [sendBack, setSendBack] = useState(false)
  const [reason, setReason] = useState('')
  useEffect(() => setHl(q.data?.fields.find((f) => f.needs_check)?.line ?? undefined), [q.data])
  const refresh = () => { qc.invalidateQueries({ queryKey: ['platform'] }); onDone() }
  const approve = useMutation({ mutationFn: () => post(`/platform/tasks/${id}/approve`, {}), onSuccess: refresh })
  const back = useMutation({ mutationFn: () => post(`/platform/tasks/${id}/send-back`, { reason }), onSuccess: () => { setSendBack(false); setReason(''); refresh() } })

  return (
    <Async q={q}>{(t) => {
      const m = asModule(t.module), hex = moduleTheme[m].hex
      return (
        <div className="space-y-4">
          <Card className="overflow-hidden">
            <div className="h-1.5" style={{ background: `linear-gradient(90deg, ${hex}, ${moduleTheme[m].hex2})` }} />
            <div className="p-5">
              <div className="flex flex-wrap items-start gap-3">
                <ModuleIcon module={t.module} size={48} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2 text-[13px]"><b style={{ color: hex }}>{t.module_name}</b><WaitChip t={t} />
                    {t.priority === 'urgent' && <StatusChip status="critical">Urgent</StatusChip>}</div>
                  <h2 className="mt-1 text-[22px] leading-7">{t.title}</h2>
                  {t.detail && <p className="text-text2 text-[14px]">{t.detail}</p>}
                </div>
                <div className="flex flex-col items-end gap-2">
                  <Button icon={ArrowUpRight} style={{ background: hex }} onClick={() => nav(moduleBase(t.module))}>{t.next_step}</Button>
                  <button className="text-[13px] font-semibold text-cobalt-text cursor-pointer" onClick={() => nav(moduleBase(t.module))}>Open in {t.module_name}</button>
                </div>
              </div>
              <div className="mt-4 grid gap-2 sm:grid-cols-2 2xl:grid-cols-4">
                <Fact icon={User} label="Patient" value={t.patient ?? '—'} color="#EC4899" />
                <Fact icon={Bed} label="Place" value={[t.place, t.bed && `bed ${t.bed}`].filter(Boolean).join(', ') || '—'} color="#14B8A6" />
                <Fact icon={Users} label="For" value={t.assigned_to ?? t.assigned_role ?? 'Anyone'} color="#8B5CF6" />
                <Fact icon={Clock} label="Since" value={ago(t.created_at)} color="#F59E0B" />
              </div>
            </div>
          </Card>

          {t.fields.length > 0 && (
            <div className="grid gap-4 2xl:grid-cols-[minmax(0,1fr)_260px] xl:grid-cols-[minmax(0,1fr)_220px]">
              <Card className="p-5">
                <div className="mb-3 flex items-center gap-2"><FileText className="size-5 text-cobalt" /><h3 className="flex-1 text-[17px]">Values read</h3><LocalAIBadge /></div>
                <div className="divide-y divide-line">
                  {t.fields.map((f) => (
                    <div key={f.id} onClick={() => setHl(f.line ?? undefined)}
                      className={clsx('flex cursor-pointer items-center gap-3 rounded-xl px-2.5 py-2.5 hover:bg-mist', f.needs_check && 'bg-watch-bg/60')}>
                      <div className="min-w-0 flex-1">
                        <div className="text-[12.5px] text-text3">{f.label}</div>
                        <div className="flex flex-wrap items-center gap-2 font-semibold text-[14.5px]">{f.value}{f.needs_check && <StatusChip status="watch">Check this</StatusChip>}</div>
                      </div>
                      <SourceChip onClick={() => setHl(f.line ?? undefined)}>{f.source}</SourceChip>
                    </div>
                  ))}
                </div>
              </Card>
              <div>
                <DocumentPreview title={t.document ? `${t.document.page_count} pages` : 'Document'} lines={16} highlight={hl} color={hex} />
                {t.document && <p className="mt-2 text-center text-[12.5px] text-text3">From {t.document.uploaded_by} · {ago(t.document.received_at)}</p>}
              </div>
            </div>
          )}

          {t.history.length > 0 && (
            <Card className="p-4">
              {t.history.map((h, i) => (
                <div key={i} className="flex items-center gap-2 text-[13.5px]"><ShieldCheck className="size-4 text-good" /><b>{h.by}</b> {h.decision.replace('_', ' ')}<span className="text-text3">· {fmtDateTime(h.decided_at)}</span></div>
              ))}
            </Card>
          )}

          {t.status === 'open' || t.status === 'in_progress' ? (
            <IfCan module={t.module} waitingFor={t.assigned_role ?? undefined}>
              <ApprovalBar who={me?.full_name ?? ''} role={t.role_label} primary="Approve and send" loading={approve.isPending}
                onPrimary={() => approve.mutate()} onSendBack={() => setSendBack(true)} />
            </IfCan>
          ) : <EmptyState icon={Inbox} title="This task is closed" />}
          {approve.error && <p className="text-critical text-[14px]">{(approve.error as Error).message}</p>}

          <Modal open={sendBack} onClose={() => setSendBack(false)} title="Send back"
            footer={<><Button variant="secondary" onClick={() => setSendBack(false)}>Cancel</Button><Button variant="danger" disabled={!reason.trim()} loading={back.isPending} onClick={() => back.mutate()}>Send back</Button></>}>
            <Field label="Why?" error={back.error ? (back.error as Error).message : undefined}>
              <Textarea autoFocus value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Short reason" />
            </Field>
          </Modal>
        </div>
      )
    }}</Async>
  )
}
