import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, CloudOff, Download, FileCheck2, Pill, RefreshCw, Search, Send, XCircle } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Avatar, Button, Card, Chip, EmptyState, Input, Loading, ModuleHero, StatusChip, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDate, fmtDateTime, fmtTime } from '../../../lib/format'
import { downloadFile, type Patient } from '../lib'

type Attempt = { at: string; attempt?: number; result?: string }
type Item = { id: string; signed_at: string; signed_by: string; export_status: string; export_error: string | null; exported_at: string | null
  patient: Patient; summary: string | null; medicines: number; attempts: Attempt[] }
type Page = { total: number; failed: number; items: Item[]; has_more: boolean }
const PERIODS = [['today', 'Today'], ['week', '7 days'], ['month', '30 days'], ['all', 'All']] as const

export function Signed() {
  const [sp, setSp] = useSearchParams()
  const [search, setSearch] = useState('')
  const period = sp.get('period') ?? 'month'
  const exp = sp.get('export') ?? 'all'
  const set = (k: string, v: string) => { const n = new URLSearchParams(sp); n.set(k, v); setSp(n, { replace: true }) }
  const q = useInfiniteQuery({
    queryKey: ['scribe', 'signed', search, period, exp],
    initialPageParam: 0,
    queryFn: ({ pageParam }) => api<Page>(`/scribe/signed?period=${period}&export=${exp}&limit=12&offset=${pageParam}${search ? `&search=${encodeURIComponent(search)}` : ''}`),
    getNextPageParam: (last, all) => (last.has_more ? all.reduce((a, p) => a + p.items.length, 0) : undefined),
  })
  const first = q.data?.pages[0]
  const items = q.data?.pages.flatMap((p) => p.items) ?? []

  return (
    <div className="space-y-5">
      <ModuleHero module="scribe" icon={FileCheck2} title="Signed notes" subtitle="Every signed note, where it went, and anything that did not arrive"
        stats={[{ label: 'Signed', value: first?.total ?? '…', icon: CheckCircle2 }, { label: 'Not in clinic software', value: first?.failed ?? '…', icon: CloudOff }]} />

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative w-full max-w-xs"><Search className="absolute left-3 top-3 size-4 text-text3" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search patient" className="pl-9" /></div>
        {PERIODS.map(([k, l]) => <Chip key={k} color="scribe" active={period === k} onClick={() => set('period', k)}>{l}</Chip>)}
        <span className="mx-1 h-6 w-px bg-line" />
        <Chip color="scribe" active={exp === 'all'} onClick={() => set('export', 'all')}>All</Chip>
        <Chip color="scribe" icon={AlertTriangle} active={exp === 'failed'} onClick={() => set('export', 'failed')}>Not sent{first ? ` · ${first.failed}` : ''}</Chip>
        <Chip color="scribe" icon={CheckCircle2} active={exp === 'sent'} onClick={() => set('export', 'sent')}>Sent</Chip>
      </div>

      {q.isLoading ? <Loading /> : items.length === 0 ? <Card><EmptyState color="scribe" icon={FileCheck2} title="No signed notes here" hint="Try another period or filter" /></Card> : (
        <div className="space-y-2.5">
          {items.map((n) => <NoteRow key={n.id} n={n} />)}
          {q.hasNextPage && <div className="flex justify-center pt-2"><Button variant="secondary" loading={q.isFetchingNextPage} onClick={() => q.fetchNextPage()}>Show more</Button></div>}
        </div>
      )}
    </div>
  )
}

function NoteRow({ n }: { n: Item }) {
  const qc = useQueryClient()
  const failed = n.export_status === 'failed'
  const [msg, setMsg] = useState<string | null>(null)
  const resend = useMutation({ mutationFn: () => post<{ ok: boolean }>(`/scribe/notes/${n.id}/resend`),
    onSuccess: (r) => { setMsg(r.ok ? 'Sent' : 'Still not answering'); qc.invalidateQueries({ queryKey: ['scribe', 'signed'] }) } })
  return (
    <Card className={clsx('p-4', failed && 'border-l-4 border-l-critical')}>
      <div className="flex flex-wrap items-center gap-3">
        <Avatar name={n.patient.name} size={40} />
        <div className="min-w-[200px] flex-1">
          <div className="font-semibold">{n.patient.name}<span className="ml-1.5 font-normal text-text3">{n.patient.age}</span></div>
          <div className="truncate text-[13px] text-text2">{n.summary ?? '—'}</div>
        </div>
        <span className="inline-flex h-7 items-center gap-1 rounded-full bg-[#F1EAFF] px-2.5 text-[12.5px] font-semibold text-[#6d28d9]"><Pill className="size-3.5" />{n.medicines}</span>
        <div className="w-[150px] text-[12.5px]"><div className="font-semibold">{n.signed_by}</div><div className="text-text3">{fmtDateTime(n.signed_at)}</div></div>
        {failed ? <StatusChip status="critical" icon={CloudOff}>Not in clinic software</StatusChip> : <StatusChip status="good" icon={Send}>Sent</StatusChip>}
        <div className="flex gap-1.5">
          {failed && <Button size="sm" icon={RefreshCw} loading={resend.isPending} onClick={() => resend.mutate()}>Send again</Button>}
          <Button size="sm" variant="secondary" icon={Download} onClick={() => downloadFile(`/scribe/notes/${n.id}/download`, `note-${n.patient.name.replace(/\s+/g, '-')}.txt`)}>Download</Button>
        </div>
      </div>
      {failed && (
        <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl bg-critical-bg/60 px-3 py-2">
          <span className="text-[12.5px] font-semibold text-critical">{n.export_error ?? 'Did not arrive'}</span>
          <span className="flex-1" />
          {n.attempts.map((a, i) => (
            <span key={i} className="inline-flex h-6 items-center gap-1 rounded-full bg-white px-2 text-[12px] font-semibold">
              {a.result === 'sent' ? <CheckCircle2 className="size-3.5 text-good" /> : <XCircle className="size-3.5 text-critical" />}
              Try {a.attempt ?? i + 1} · {fmtDate(a.at) === fmtDate(new Date().toISOString()) ? fmtTime(a.at) : fmtDateTime(a.at)}
            </span>
          ))}
          {msg && <StatusChip status={msg === 'Sent' ? 'good' : 'watch'}>{msg}</StatusChip>}
        </div>
      )}
    </Card>
  )
}
