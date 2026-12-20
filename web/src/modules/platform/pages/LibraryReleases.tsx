import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, CheckCircle2, ChevronDown, ChevronRight, Fingerprint, ListChecks, PackageCheck, User, XCircle } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Async, Button, Card, EmptyState, Field, Modal, PageTitle, QueueRow, Select, StatusChip, Tabs, Textarea } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { IfCan } from '../../../lib/auth'
import { fmtDate, fmtDateTime } from '../../../lib/format'
import { LIB, useReleases, useSources, useUpdates } from '../library/api'
import { changeMeta, kindMeta, releaseMeta, sourceMeta, type Change, type Release } from '../library/lib'
import { ChangeChip, DiffTable, LibraryNav } from '../library/parts'

type StatusF = '' | 'staged' | 'published' | 'rejected'

export function LibraryReleases() {
  const { id } = useParams()
  const nav = useNavigate()
  const [sp, setSp] = useSearchParams()
  const source = sp.get('source') ?? ''
  const status = (sp.get('status') ?? '') as StatusF
  const set = (k: string, v: string) => { const n = new URLSearchParams(sp); if (v) n.set(k, v); else n.delete(k); setSp(n, { replace: true }) }
  const sources = useSources()
  const updates = useUpdates()
  const q = useReleases(source, status)
  const open = (r: Release) => nav(`/admin/library/releases/${r.id}${sp.size ? `?${sp}` : ''}`)

  return (
    <div className="space-y-5">
      <PageTitle title="Releases" subtitle="Every new version is diffed and reviewed before it is used" />
      <LibraryNav updates={updates.data?.length} />
      <div className="flex flex-wrap items-center gap-3">
        <Tabs<StatusF> value={status} onChange={(v) => set('status', v)} items={[
          { value: '', label: 'All' }, { value: 'staged', label: 'To review', icon: ListChecks }, { value: 'published', label: 'Published', icon: CheckCircle2 }, { value: 'rejected', label: 'Rejected', icon: XCircle },
        ]} />
        <Select aria-label="Source" className="!w-56" value={source} onChange={(e) => set('source', e.target.value)}>
          <option value="">All sources</option>
          {sources.data?.sources.map((s) => <option key={s.key} value={s.key}>{sourceMeta(s.key).short}</option>)}
        </Select>
      </div>
      <div className="grid gap-5 lg:grid-cols-[minmax(320px,420px)_1fr]">
        <Async q={q}>{(rows) => rows.length === 0 ? <Card><EmptyState icon={PackageCheck} title="No releases here" /></Card> : (
          <div className="space-y-2" data-testid="release-list">
            {rows.map((r) => {
              const m = sourceMeta(r.source_key), st = releaseMeta(r.status)
              return (
                <QueueRow key={r.id} icon={m.icon} active={r.id === id} onClick={() => open(r)}
                    title={<span>{m.short} <span className="font-mono text-text3">{r.version}</span></span>}
                    meta={<span className="inline-flex items-center gap-2">{fmtDate(r.released_on ?? r.fetched_at)}
                      {(['added', 'changed', 'retired'] as const).map((c) => r.counts?.[c] ? <span key={c} style={{ color: changeMeta(c).hex }} className="font-semibold">{c === 'added' ? '+' : c === 'retired' ? '−' : '~'}{r.counts[c]}</span> : null)}</span>}
                    right={<StatusChip status={st.status}>{st.label}</StatusChip>} />
              )
            })}
          </div>
        )}</Async>
        {id ? <ReleaseDetail id={id} /> : <Card className="hidden lg:block"><EmptyState icon={ListChecks} title="Pick a release" hint="See what it adds, changes and retires." /></Card>}
      </div>
    </div>
  )
}

type CF = 'all' | 'added' | 'changed' | 'retired'

function ReleaseDetail({ id }: { id: string }) {
  const qc = useQueryClient()
  const [f, setF] = useState<CF>('all')
  const [rejecting, setRejecting] = useState(false)
  const [note, setNote] = useState('')
  const q = useQuery({ queryKey: [...LIB, 'release', id], queryFn: () => api<Release>(`/library/releases/${id}`) })
  const done = () => { qc.invalidateQueries({ queryKey: [...LIB] }); setRejecting(false) }
  const publish = useMutation({ mutationFn: () => post(`/library/releases/${id}/publish`), onSuccess: done })
  const reject = useMutation({ mutationFn: () => post(`/library/releases/${id}/reject`, { reason: note }), onSuccess: done })

  return (
    <Async q={q}>{(r) => {
      const m = sourceMeta(r.source_key), st = releaseMeta(r.status)
      const changes = r.changes ?? []
      const count = (c: Exclude<CF, 'all'>) => r.counts?.[c] ?? changes.filter((x) => x.change === c).length
      const shown = f === 'all' ? changes : changes.filter((x) => x.change === f)
      return (
        <div className="space-y-4">
          <Card className="overflow-hidden" data-testid="release-detail">
            <div className="flex flex-wrap items-center gap-3 border-b border-line p-5">
              <span className="inline-flex size-9 items-center justify-center rounded-lg" style={{ background: `${m.hex}14`, color: m.hex }}><m.icon className="size-[18px]" /></span>
              <div className="min-w-0 flex-1"><h2 className="text-[17px] leading-6">{m.short} {r.version}</h2><div className="text-[13px] text-text3">{r.source_name ?? r.source_key}</div></div>
              <span className="rounded-md border border-line bg-subtle px-2 py-0.5 text-[12.5px] font-medium">{st.label}</span>
            </div>
            <div className="flex flex-wrap gap-2 p-4 text-[13px]">
              <Meta icon={CalendarDays} v={`Released ${fmtDate(r.released_on)}`} />
              <Meta icon={CalendarDays} v={`Fetched ${fmtDateTime(r.fetched_at)}`} />
              {r.checksum && <Meta icon={Fingerprint} v={r.checksum.slice(0, 12)} />}
              {r.approved_at && <Meta icon={User} v={`${r.approved_by_name ?? r.approved_by ?? 'Reviewer'} · ${fmtDateTime(r.approved_at)}`} />}
            </div>
            {r.notes && <p className="mx-4 mb-4 rounded-lg bg-mist px-3 py-2 text-[13.5px] text-text2">{r.notes}</p>}
          </Card>

          <div className="flex flex-wrap gap-2">
            {(['all', 'added', 'changed', 'retired'] as const).map((c) => (
              <button key={c} type="button" onClick={() => setF(c)} className={f === c ? 'rounded-full ring-2 ring-cobalt ring-offset-1' : 'rounded-full opacity-80 hover:opacity-100'}>
                {c === 'all' ? <span className="inline-flex h-6 items-center rounded-md bg-mist px-2 text-[12.5px] font-semibold text-text2">All {changes.length}</span> : <ChangeChip change={c} n={count(c)} />}
              </button>
            ))}
          </div>
          <Card className="divide-y divide-line">
            {shown.length === 0 ? <EmptyState icon={ListChecks} title="No changes in this list" /> : shown.slice(0, 300).map((c, i) => <ChangeRow key={c.id ?? `${c.code}-${i}`} c={c} />)}
            {shown.length > 300 && <p className="p-3 text-center text-[13px] text-text3">Showing 300 of {shown.length}</p>}
          </Card>

          {r.status === 'staged' && (
            <IfCan module="platform" action="approve" waitingFor="a library reviewer">
              <Card className="sticky bottom-4 flex flex-wrap items-center gap-3 px-5 py-3.5 shadow-[0_12px_32px_-12px_rgba(14,22,51,.35)]">
                <span className="flex-1 text-[14px]">Publishing makes this the current {m.short} release. Hospital catalogues change only when a reviewer accepts.</span>
                {publish.error && <span className="text-[13px] text-critical">{publish.error.message}</span>}
                <Button variant="secondary" icon={XCircle} onClick={() => setRejecting(true)}>Reject</Button>
                <Button variant="success" icon={CheckCircle2} loading={publish.isPending} onClick={() => publish.mutate()}>Publish</Button>
              </Card>
            </IfCan>
          )}
          <Modal open={rejecting} onClose={() => setRejecting(false)} title={`Reject ${m.short} ${r.version}`}
            footer={<Button variant="danger" icon={XCircle} disabled={!note.trim()} loading={reject.isPending} onClick={() => reject.mutate()}>Reject</Button>}>
            <Field label="Why"><Textarea value={note} onChange={(e) => setNote(e.target.value)} /></Field>
            {reject.error && <p className="mt-2 text-[13px] text-critical">{reject.error.message}</p>}
          </Modal>
        </div>
      )
    }}</Async>
  )
}

function Meta({ icon: Icon, v }: { icon: typeof User; v: string }) {
  return <span className="inline-flex items-center gap-1.5 rounded-md bg-mist px-2 py-0.5 font-medium text-text2"><Icon className="size-3.5" />{v}</span>
}

function ChangeRow({ c }: { c: Change }) {
  const [open, setOpen] = useState(false)
  const canOpen = c.change === 'changed' || !!c.after || !!c.before
  const kind = c.kind ?? (typeof c.after?.kind === 'string' ? c.after.kind : typeof c.before?.kind === 'string' ? c.before.kind : null)
  const display = c.display ?? (typeof c.after?.display === 'string' ? c.after.display : typeof c.before?.display === 'string' ? c.before.display : c.code)
  const K = kind ? kindMeta(kind) : null
  return (
    <div className="px-4 py-2.5">
      <button type="button" disabled={!canOpen} onClick={() => setOpen(!open)} className="flex w-full items-center gap-3 text-left cursor-pointer disabled:cursor-default">
        {canOpen ? (open ? <ChevronDown className="size-4 text-text3" /> : <ChevronRight className="size-4 text-text3" />) : <span className="w-4" />}
        {K && <span className="inline-flex size-7 items-center justify-center rounded-lg" style={{ background: `${K.hex}1f`, color: K.hex }}><K.icon className="size-4" /></span>}
        <span className="min-w-0 flex-1 truncate"><b>{display}</b> <span className="font-mono text-[12.5px] text-text3">{c.code}</span></span>
        <ChangeChip change={c.change} />
      </button>
      {open && <div className="mt-2 pl-7"><DiffTable before={c.before} after={c.after} all={c.change !== 'changed'} /></div>}
    </div>
  )
}
