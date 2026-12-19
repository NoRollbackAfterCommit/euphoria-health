import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, ChevronRight, Clock, FileStack, FlaskConical, Inbox, PauseCircle, Plus, Send, Settings2, TimerReset, Upload } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Async, Avatar, Button, Card, Chip, EmptyState, Field, Input, Modal, ModuleHero, Select, StatusChip, clsx } from '../../../components/ui'
import { api } from '../../../lib/api'
import { ago, fmtTime } from '../../../lib/format'
import { ReportStatusChip, SOURCE_ICON, STATUS, who, type QueueRow, type ReportStatus, type Summary } from '../lib'

type Hold = { id: string; test: string; value: string; unit: string; held_minutes: number; patient: { name: string } }
const FILTERS: (ReportStatus | 'all')[] = ['all', 'needs_check', 'on_hold', 'reading', 'ready', 'sent', 'failed']

export function Queue() {
  const [filter, setFilter] = useState<ReportStatus | 'all'>('all')
  const [adding, setAdding] = useState(false)
  const sum = useQuery({ queryKey: ['reports', 'summary'], queryFn: () => api<Summary>('/reports/summary') })
  const rows = useQuery({ queryKey: ['reports', 'queue'], queryFn: () => api<QueueRow[]>('/reports/queue') })
  const holds = useQuery({ queryKey: ['reports', 'holds', 'held'], queryFn: () => api<Hold[]>('/reports/holds/list?state=held') })
  const s = sum.data
  const waiting = (s?.counts.needs_check ?? 0) + (s?.counts.on_hold ?? 0) + (s?.counts.ready ?? 0)

  return (
    <div className="space-y-5">
      <ModuleHero module="reports" icon={FlaskConical} title="Report queue" subtitle={`Meghna Diagnostics · today · ${waiting} waiting for a person`}
        actions={<><Button variant="secondary" icon={Plus} onClick={() => setAdding(true)}>Add a report</Button></>}
        stats={s && [
          { label: 'need a check', value: s.counts.needs_check ?? 0, icon: TimerReset },
          { label: 'on hold', value: s.holds, icon: PauseCircle },
          { label: 'ready', value: s.counts.ready ?? 0, icon: Send },
          { label: 'sent today', value: s.sent_today, icon: Inbox },
        ]} />

      {s?.intake.some((i) => i.state === 'error') && (
        <Card className="flex flex-wrap items-center gap-3 border-critical/30 bg-critical-bg px-4 py-3">
          <AlertTriangle className="size-5 text-critical" />
          <div className="flex-1 text-[14px]"><b>Email inbox:</b> one PDF could not be opened</div>
          <Button size="sm" variant="secondary" onClick={() => setFilter('failed')}>Show it</Button>
          <Link to="/reports/settings"><Button size="sm" variant="ghost" icon={Settings2}>Lab settings</Button></Link>
        </Card>
      )}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {FILTERS.map((f) => {
              const n = f === 'all' ? s?.total_today : s?.counts[f] ?? 0
              return (
                <Chip key={f} color="reports" active={filter === f} onClick={() => setFilter(f)} icon={f === 'all' ? FileStack : STATUS[f].icon}>
                  {f === 'all' ? 'All' : STATUS[f].label} <span className="opacity-70">{n ?? 0}</span>
                </Chip>
              )
            })}
          </div>
          <Async q={rows}>{(list) => {
            const shown = list.filter((r) => filter === 'all' || r.status === filter)
            if (!shown.length) return <Card><EmptyState icon={Inbox} color="reports" title="Nothing here" hint="New reports appear as soon as the lab finalises them." /></Card>
            return <div className="space-y-2">{shown.map((r) => <Row key={r.id} r={r} />)}</div>
          }}</Async>
        </div>

        <div className="space-y-4">
          <Card className="overflow-hidden">
            <div className="flex items-center gap-2 bg-gradient-to-r from-[#e11d48] to-[#f43f5e] px-4 py-3 text-white">
              <PauseCircle className="size-5" /><b className="flex-1">Held from patients</b>
              <span className="rounded-full bg-white/25 px-2 text-[13px] font-semibold">{holds.data?.length ?? 0}</span>
            </div>
            <div className="space-y-2 p-3">
              {holds.data?.length === 0 && <div className="py-4 text-center text-[13px] text-text3">No result on hold</div>}
              {holds.data?.map((h) => (
                <Link key={h.id} to={`/reports/holds?id=${h.id}`} className="flex items-center gap-3 rounded-xl bg-critical-bg/60 px-3 py-2.5 hover:bg-critical-bg">
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-[14px] font-semibold">{h.test} <span className="text-critical">{h.value} {h.unit}</span></div>
                    <div className="truncate text-[12.5px] text-text3">{h.patient.name}</div>
                  </div>
                  <StatusChip status="critical" icon={Clock}>{h.held_minutes} min</StatusChip>
                </Link>
              ))}
              <Link to="/reports/holds"><Button variant="secondary" size="sm" className="mt-1 w-full">Open results on hold</Button></Link>
            </div>
          </Card>

          <Card className="p-4">
            <div className="mb-3 flex items-center gap-2 font-heading text-[16px]">How reports arrive</div>
            <div className="space-y-2">
              {s?.intake.map((i) => {
                const I = SOURCE_ICON[i.source] ?? Upload
                const err = i.state === 'error'
                return (
                  <div key={i.key} className={clsx('flex items-center gap-3 rounded-xl px-3 py-2.5', err ? 'bg-critical-bg' : 'bg-mist')}>
                    <span className={clsx('inline-flex size-9 items-center justify-center rounded-xl text-white', err ? 'bg-critical' : 'bg-gradient-to-br from-[#8b5cf6] to-[#ec4899]')}><I className="size-4.5" /></span>
                    <div className="min-w-0 flex-1 leading-tight">
                      <div className="text-[14px] font-semibold">{i.label}</div>
                      <div className="truncate text-[12.5px] text-text3">{i.message ?? `Last ${i.last_at ? fmtTime(i.last_at) : '—'}`}</div>
                    </div>
                    <StatusChip status={err ? 'critical' : 'good'}>{err ? 'Check' : i.state === 'connected' ? 'Connected' : 'Watching'}</StatusChip>
                  </div>
                )
              })}
            </div>
          </Card>
        </div>
      </div>
      <AddReport open={adding} onClose={() => setAdding(false)} />
    </div>
  )
}

function Row({ r }: { r: QueueRow }) {
  const nav = useNavigate()
  const st = STATUS[r.status]
  const SrcIcon = SOURCE_ICON[r.source] ?? Upload
  const to = r.status === 'on_hold' ? `/reports/holds` : r.status === 'ready' || r.status === 'sent' ? `/reports/${r.id}/explanation` : `/reports/${r.id}/check`
  return (
    <div onClick={() => nav(to)}
      className="group flex cursor-pointer items-center gap-3 rounded-2xl border border-line bg-white py-2.5 pl-2.5 pr-3 transition hover:-translate-y-px hover:shadow-[0_8px_20px_-12px_rgba(14,22,51,.3)]">
      <span className="inline-flex size-11 shrink-0 items-center justify-center rounded-2xl text-white" style={{ background: `linear-gradient(135deg, ${st.color}, ${st.color}bb)` }}>
        <st.icon className="size-5" />
      </span>
      <Avatar name={r.patient.name} size={34} />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2"><span className="truncate font-semibold">{r.patient.name}</span><span className="text-[12.5px] text-text3">{who(r.patient)}</span></div>
        <div className="truncate text-[13px] text-text2">{r.panel} · <span className={clsx(r.status === 'on_hold' || r.status === 'failed' ? 'text-critical font-semibold' : '')}>{r.note}</span></div>
      </div>
      <div className="hidden items-center gap-1.5 text-[12.5px] text-text3 md:flex" title={r.source_label}><SrcIcon className="size-4" />{fmtTime(r.received_at)}</div>
      {r.tests > 0 && (
        <div className="hidden items-center gap-1 lg:flex">
          <span className="rounded-lg bg-mist px-2 py-0.5 text-[12px] font-semibold text-text2" title="Tests">{r.tests}</span>
          {r.outside > 0 && <span className="rounded-lg bg-watch-bg px-2 py-0.5 text-[12px] font-semibold text-watch" title="Outside range">{r.outside} out</span>}
          {r.unsure > 0 && <span className="rounded-lg bg-[#FEF3C7] px-2 py-0.5 text-[12px] font-semibold text-[#92400E]" title="Reader unsure">{r.unsure} ?</span>}
        </div>
      )}
      <div className="w-[136px] text-right"><ReportStatusChip status={r.status} /></div>
      <ChevronRight className="size-4 text-text3 transition group-hover:translate-x-0.5" />
      <span className="sr-only">{ago(r.received_at)}</span>
    </div>
  )
}

function AddReport({ open, onClose }: { open: boolean; onClose: () => void }) {
  const qc = useQueryClient()
  const [pid, setPid] = useState('')
  const [panel, setPanel] = useState('Complete blood count')
  const [file, setFile] = useState<File | null>(null)
  const pts = useQuery({ queryKey: ['reports', 'patients', ''], queryFn: () => api<{ id: string; name: string; mrn: string }[]>('/reports/patients'), enabled: open })
  const m = useMutation({
    mutationFn: () => {
      const fd = new FormData()
      fd.append('patient_id', pid); fd.append('panel', panel); if (file) fd.append('file', file)
      return api('/reports/upload', { method: 'POST', body: fd })
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['reports'] }); onClose(); setFile(null) },
  })
  return (
    <Modal open={open} onClose={onClose} title="Add a report" footer={<>
      <Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button icon={Upload} disabled={!pid || !file} loading={m.isPending} onClick={() => m.mutate()}>Add to queue</Button></>}>
      <div className="space-y-4">
        <Field label="Patient"><Select value={pid} onChange={(e) => setPid(e.target.value)}>
          <option value="">Choose…</option>{pts.data?.map((p) => <option key={p.id} value={p.id}>{p.name} · {p.mrn}</option>)}</Select></Field>
        <Field label="Report"><Input value={panel} onChange={(e) => setPanel(e.target.value)} /></Field>
        <label className="flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-[#C4B5FD] bg-[#F5F3FF] p-6 text-center">
          <Upload className="size-7 text-[#8B5CF6]" />
          <span className="text-[14px] font-semibold">{file ? file.name : 'Choose a finalised PDF'}</span>
          <input type="file" accept="application/pdf,image/*" className="hidden" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        {m.error && <p className="text-[13px] text-critical">{(m.error as Error).message}</p>}
      </div>
    </Modal>
  )
}
