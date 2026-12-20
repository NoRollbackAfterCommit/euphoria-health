import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, Bot, CheckCircle2, Hourglass, Inbox, MessageSquareReply, Paperclip, Pencil, Plus, Sparkles, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApprovalBar, Async, Avatar, Button, Card, EmptyState, LocalAIBadge, ModuleHero, Select, Textarea, clsx } from '../../../components/ui'
import { api, post, put } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { fmtDate, fmtDateTime } from '../../../lib/format'
import { Flash, SchemeChip, type Header } from '../lib'

type QRow = { id: string; claim_id: string; received_at: string; query_text: string; due_on: string | null; status: string; patient_name: string; age: number
  scheme: string; package_name: string; reply_status: string | null; days_left: number | null; due_soon: boolean }
type Seg = { type: 'text'; text: string } | { type: 'source'; label: string; check: boolean }
type Page = { page_id: string; page_no: number; doc_type: string; label: string }
type Detail = { query: QRow; claim: Header; reply: { id: string; status: string; body: string; segments: Seg[]; template_key: string | null; checks: number; approved_by: string | null; approved_at: string | null } | null
  attachments: Page[]; available_pages: Page[]; templates: { key: string; name: string }[] }

export function Queries() {
  const { qid } = useParams()
  const nav = useNavigate()
  const q = useQuery({ queryKey: ['claims', 'queries'], queryFn: () => api<QRow[]>('/claims/queries/list') })
  useEffect(() => { if (!qid && q.data?.length) nav(`/claims/queries/${q.data[0].id}`, { replace: true }) }, [qid, q.data, nav])
  const open = q.data?.filter((x) => x.status === 'open') ?? []
  return (
    <div className="space-y-5">
      <ModuleHero module="claims" icon={MessageSquareReply} title="Payer queries" subtitle="Reply with the pages that prove it"
        stats={q.data && [{ label: 'open', value: open.length, icon: Inbox }, { label: 'due in 2 days', value: open.filter((x) => x.due_soon).length, icon: Hourglass },
          { label: 'drafts waiting', value: open.filter((x) => x.reply_status === 'draft').length, icon: Pencil }]} />
      <div className="grid gap-4 lg:grid-cols-[340px_1fr]">
        <Async q={q}>{(rows) => (
          <div className="space-y-2">
            {rows.map((r) => <QueryCard key={r.id} r={r} active={r.id === qid} onClick={() => nav(`/claims/queries/${r.id}`)} />)}
            {!rows.length && <Card><EmptyState icon={Inbox} color="claims" title="No payer queries" /></Card>}
          </div>
        )}</Async>
        {qid ? <QueryDetail key={qid} qid={qid} /> : <Card><EmptyState icon={MessageSquareReply} color="claims" title="Pick a query" /></Card>}
      </div>
    </div>
  )
}

function Countdown({ d }: { d: number | null }) {
  if (d == null) return null
  const col = d <= 1 ? '#D92D20' : d <= 2 ? '#D9822B' : '#17A05D'
  return (
    <span className="inline-flex flex-col items-center justify-center rounded-lg px-2.5 py-1 text-white" style={{ background: col }}>
      <span className="text-[19px] font-semibold leading-7">{Math.max(d, 0)}</span><span className="text-[10px] font-semibold uppercase">{d === 1 ? 'day' : 'days'}</span>
    </span>
  )
}

function QueryCard({ r, active, onClick }: { r: QRow; active: boolean; onClick: () => void }) {
  const done = r.status !== 'open'
  return (
    <button onClick={onClick} className={clsx('flex w-full gap-3 rounded-lg border bg-white p-3.5 text-left transition', active ? 'border-[#D48806]  ring-2 ring-[#D48806]/25' : 'border-line hover:bg-mist', done && 'opacity-70')}>
      {done ? <span className="inline-flex size-12 items-center justify-center rounded-lg bg-good-bg"><CheckCircle2 className="size-6 text-good" /></span> : <Countdown d={r.days_left} />}
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2"><b className="truncate">{r.patient_name}</b><span className="text-[12px] text-text3">{r.scheme}</span></div>
        <div className="line-clamp-2 text-[12.5px] text-text2">{r.query_text}</div>
        <div className="mt-1 flex gap-1.5">
          {r.reply_status === 'draft' && <span className="rounded-md bg-[#FEF6E7] px-2 py-0.5 text-[11px] font-semibold text-[#93520C]">Draft ready</span>}
          {r.reply_status === 'approved' && <span className="rounded-md bg-good-bg px-2 py-0.5 text-[11px] font-semibold text-[#067647]">Replied</span>}
          {!r.reply_status && <span className="rounded-md bg-mist px-2 py-0.5 text-[11px] font-semibold text-text2">No reply yet</span>}
        </div>
      </div>
    </button>
  )
}

function QueryDetail({ qid }: { qid: string }) {
  const qc = useQueryClient()
  const { me } = useAuth()
  const [tpl, setTpl] = useState('')
  const [edit, setEdit] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const q = useQuery({ queryKey: ['claims', 'query', qid], queryFn: () => api<Detail>(`/claims/queries/${qid}`) })
  const set = (d: Detail, m?: string) => { qc.setQueryData(['claims', 'query', qid], d); qc.invalidateQueries({ queryKey: ['claims', 'queries'] }); if (m) { setMsg(m); setTimeout(() => setMsg(null), 3000) } }
  const draft = useMutation({ mutationFn: () => post<Detail>(`/claims/queries/${qid}/draft`, { template_key: tpl || q.data?.templates[0].key }), onSuccess: (d) => set(d, 'Draft ready. Check the marked value.') })
  const save = useMutation({ mutationFn: (b: { body?: string; add_page_ids?: string[]; remove_page_ids?: string[] }) => put<Detail>(`/claims/replies/${q.data!.reply!.id}`, b),
    onSuccess: (d) => { setEdit(null); set(d, 'Saved') } })
  const approve = useMutation({ mutationFn: () => post<Detail>(`/claims/replies/${q.data!.reply!.id}/approve`), onSuccess: (d) => set(d, 'Reply approved') })
  const back = useMutation({ mutationFn: () => post(`/claims/replies/${q.data!.reply!.id}/send-back`, { reason: 'Needs another look' }), onSuccess: () => { setMsg('Sent back'); qc.invalidateQueries({ queryKey: ['claims'] }) } })

  return (
    <Async q={q}>{(d) => {
      const r = d.reply
      const draftMode = r?.status === 'draft'
      const attIds = new Set(d.attachments.map((a) => a.page_id))
      return (
        <div className="space-y-4">
          <Card className="p-5">
            <div className="flex flex-wrap items-center gap-3">
              <Avatar name={d.claim.patient.name} size={40} />
              <div className="flex-1"><div className="text-[15px] font-semibold">{d.claim.patient.name}, {d.claim.patient.age}</div><div className="text-[13px] text-text2">{d.claim.package.name}</div></div>
              <SchemeChip s={d.claim.scheme} />
              {d.query.status === 'open' && <span className={clsx('rounded-md px-3 py-1 text-[12.5px] font-semibold', (d.query.days_left ?? 9) <= 2 ? 'bg-critical-bg text-critical' : 'bg-good-bg text-[#067647]')}>Due {fmtDate(d.query.due_on)}</span>}
            </div>
            <div className="mt-4 flex gap-3">
              <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-full bg-[#EEF4FA] text-[#285E96]"><Inbox className="size-4.5" /></span>
              <div className="rounded-lg rounded-tl-sm bg-[#F5F8FC] px-4 py-3 text-[15px]">
                <div className="mb-1 text-[11.5px] font-semibold uppercase tracking-wide text-[#285E96]">{d.claim.scheme.name} asked · {fmtDateTime(d.query.received_at)}</div>
                {d.query.query_text}
              </div>
            </div>
          </Card>

          <Card className="p-5">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-subtle text-text2"><MessageSquareReply className="size-4.5" /></span>
              <span className="text-[15px] font-semibold">Reply</span>
              {r && <span className={clsx('rounded-md px-2.5 py-0.5 text-[12px] font-semibold', draftMode ? 'bg-[#FEF6E7] text-[#93520C]' : 'bg-good-bg text-[#067647]')}>{draftMode ? 'Draft' : 'Approved'}</span>}
              <span className="ml-auto"><LocalAIBadge /></span>
            </div>
            {d.query.status === 'open' && (
              <div className="mb-4 flex flex-wrap items-center gap-2 rounded-lg bg-mist p-3">
                <Bot className="size-5 text-[#7A5AC8]" /><span className="text-[13px] text-text2">Approved wording</span>
                {d.templates.map((t) => (
                  <button key={t.key} onClick={() => setTpl(t.key)} className={clsx('h-8 rounded-md px-2 text-[12.5px] font-semibold', (tpl || r?.template_key) === t.key ? 'border-[#b8c3fb] bg-cobalt-tint text-cobalt-text' : 'bg-white text-text2 ring-1 ring-line')}>{t.name}</button>
                ))}
                <Button size="sm" className="ml-auto" icon={Sparkles} loading={draft.isPending} onClick={() => draft.mutate()}>{r ? 'Draft again' : 'Draft a reply'}</Button>
              </div>
            )}
            {!r ? <EmptyState icon={MessageSquareReply} color="claims" title="No reply yet" hint="Pick a wording and draft." /> : edit != null ? (
              <div className="space-y-2">
                <Textarea className="min-h-40" value={edit} onChange={(e) => setEdit(e.target.value)} />
                <div className="text-[12px] text-text3">Sources look like [[Nursing chart, p. 7]]. Mark a value to check with [[?…]].</div>
                <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setEdit(null)}>Cancel</Button><Button loading={save.isPending} onClick={() => save.mutate({ body: edit })}>Save</Button></div>
              </div>
            ) : (
              <div className="relative rounded-lg border border-line bg-white p-4 pr-16 text-[15px] leading-8">
                {r.segments.map((s, i) => s.type === 'text' ? <span key={i}>{s.text}</span> : (
                  <span key={i} className={clsx('mx-0.5 inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 align-middle text-[12px] font-semibold leading-5',
                    s.check ? 'bg-[#FEF6E7] text-[#93520C] ring-2 ring-[#D48806]' : 'bg-cobalt-tint text-cobalt-text')}>
                    {s.check && <AlertTriangle className="size-3.5" />}{s.label}</span>
                ))}
                {draftMode && <button className="absolute right-3 top-3 inline-flex items-center gap-1 text-[12.5px] font-semibold text-cobalt-text hover:underline" onClick={() => setEdit(r.body)}><Pencil className="size-3.5" />Edit</button>}
              </div>
            )}
            {r && r.checks > 0 && draftMode && <div className="mt-2 flex items-center gap-2 text-[13px] font-semibold text-[#93520C]"><AlertTriangle className="size-4" />{r.checks} value to check against the page before approving</div>}
          </Card>

          {r && (
            <Card className="p-5">
              <div className="mb-3 flex items-center gap-2"><Paperclip className="size-5 text-[#B5527A]" /><span className="text-[15px] font-semibold">Pages attached</span>
                <span className="rounded-md bg-[#FAF0F4] px-2 py-0.5 text-[12px] font-semibold text-[#8E3A5C]">{d.attachments.length}</span>
                {draftMode && <Button size="sm" variant="secondary" className="ml-auto" icon={Plus} onClick={() => setAdding(!adding)}>Add page</Button>}</div>
              <div className="flex flex-wrap gap-3">
                {d.attachments.map((a, i) => (
                  <div key={a.page_id} className="relative w-[120px] rounded-lg border border-line bg-white p-2">
                    <div className="mb-2 h-[90px] space-y-1.5 rounded-lg bg-mist p-2">
                      {Array.from({ length: 7 }).map((_, j) => <div key={j} className="h-1.5 rounded" style={{ width: `${50 + ((j * 29 + i * 13) % 45)}%`, background: j === 3 ? '#D48806' : '#D5DCE8' }} />)}
                    </div>
                    <div className="text-[11.5px] font-semibold leading-4">{a.label}</div>
                    {draftMode && <button className="absolute -right-2 -top-2 inline-flex size-6 items-center justify-center rounded-full bg-critical text-white" onClick={() => save.mutate({ remove_page_ids: [a.page_id] })}><X className="size-3.5" /></button>}
                  </div>
                ))}
              </div>
              {adding && (
                <div className="mt-3 flex items-center gap-2">
                  <Select defaultValue="" onChange={(e) => { if (e.target.value) { save.mutate({ add_page_ids: [e.target.value] }); setAdding(false) } }}>
                    <option value="">Choose a page from the claim file…</option>
                    {d.available_pages.filter((p) => !attIds.has(p.page_id)).map((p) => <option key={p.page_id} value={p.page_id}>{p.label}</option>)}
                  </Select>
                </div>
              )}
            </Card>
          )}
          {msg && <Flash msg={msg} />}
          {r && (draftMode
            ? <ApprovalBar who={me?.full_name ?? ''} role="Insurance desk" primary="Approve the reply" onPrimary={() => approve.mutate()} loading={approve.isPending} onSendBack={() => back.mutate()} />
            : <ApprovalBar who="" role="" primary="" onPrimary={() => {}} done={{ by: r.approved_by ?? '—', at: fmtDateTime(r.approved_at) }} />)}
        </div>
      )
    }}</Async>
  )
}
