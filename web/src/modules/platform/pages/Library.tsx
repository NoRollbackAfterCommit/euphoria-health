import { useMutation, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, ArrowRight, BadgeCheck, BookOpen, Clock, Database, ExternalLink, Hash, Inbox, ListChecks, RotateCw, Upload } from 'lucide-react'
import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Donut } from '../../../components/charts'
import { Async, Button, Card, EmptyState, ModuleHero, Panel, ProgressRing, StatTile, StatusChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { ago } from '../../../lib/format'
import { LIB, useKinds, useReleases, useSources, useUpdates } from '../library/api'
import { canCheck, checkQueued, kindMeta, KIND_ORDER, pendingReleases, SOURCE_STATE, sourceItems, sourceMeta, sourceState, takesUploads, type Source } from '../library/lib'
import { LibraryNav } from '../library/parts'

const ord = (k: string) => { const i = KIND_ORDER.indexOf(k); return i < 0 ? 99 : i }

export function Library() {
  const nav = useNavigate()
  const q = useSources()
  const staged = useReleases('', 'staged')
  const updates = useUpdates()
  const sources = q.data?.sources ?? []
  const stats = q.data?.stats
  const kinds = useKinds()
  const counts = kinds.data ?? []
  const kindTotals: Record<string, number> = { ...stats?.byKind }
  for (const r of counts) kindTotals[r.kind] = (kindTotals[r.kind] ?? 0) + r.active
  const active = counts.reduce((a, r) => a + r.active, 0)
  const verifiedPct = stats?.verified ?? (active ? Math.round((counts.reduce((a, r) => a + r.verified, 0) / active) * 100) : null)
  const toReview = counts.reduce((a, r) => a + r.to_review, 0)
  const total = stats?.total ?? (sources.reduce((a, s) => a + sourceItems(s), 0) || active)
  const pending = stats?.pendingReviews ?? staged.data?.length ?? 0
  const nUpdates = updates.data?.length ?? 0
  const byKind = Object.entries(kindTotals).filter(([, v]) => v > 0).sort(([a], [b]) => ord(a) - ord(b))
  const donut = byKind.length
    ? byKind.map(([k, v]) => ({ name: kindMeta(k).plural, value: v, color: kindMeta(k).hex }))
    : sources.filter((s) => sourceItems(s) > 0).map((s) => ({ name: sourceMeta(s.key).short, value: sourceItems(s), color: sourceMeta(s.key).hex }))

  return (
    <div className="space-y-5">
      <ModuleHero module="platform" icon={BookOpen} title="Clinical library" subtitle="Official codes and clinical content, checked and versioned"
        stats={[{ label: 'items', value: total.toLocaleString('en-IN'), icon: Database }, { label: 'sources', value: sources.length, icon: BookOpen }]} />
      <LibraryNav updates={nUpdates} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile icon={Database} label="Items in the library" value={total.toLocaleString('en-IN')} color="platform" />
        <Card className="flex items-center gap-4 p-4">
          <ProgressRing value={verifiedPct ?? 0} size={56} color="#17A05D" label={verifiedPct != null ? `${verifiedPct}%` : '—'} />
          <div><div className="text-[19px] font-semibold leading-7">Verified</div><div className="text-[13px] text-text3">against official codes</div>
            {toReview > 0 && <div className="text-[12.5px] font-semibold text-watch">{toReview} to check</div>}</div>
        </Card>
        <StatTile icon={ListChecks} label="Releases to review" value={pending} color="claims" onClick={() => nav('/admin/library/releases?status=staged')} />
        <StatTile icon={Inbox} label="Updates for your catalogue" value={nUpdates} color={nUpdates ? 'aftercare' : 'physio'} onClick={() => nav('/admin/library/updates')} />
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_2fr]">
        <Panel title={byKind.length ? 'By kind' : 'By source'} icon={Hash}>
          {donut.length ? <Donut data={donut} height={170} center={total.toLocaleString('en-IN')} /> : <EmptyState title="No items yet" />}
        </Panel>
        <Panel title="Updates for your catalogue" icon={Inbox} color="aftercare"
          action={<Link to="/admin/library/updates" className="inline-flex items-center gap-1 text-[14px] font-semibold text-cobalt-text hover:underline">Open<ArrowRight className="size-4" /></Link>}>
          <div className="flex items-center gap-5">
            <span className="text-[24px] font-semibold leading-8 tabular-nums" style={{ color: nUpdates ? '#B5527A' : '#17A05D' }}>{nUpdates}</span>
            <p className="text-[14px] text-text2">{nUpdates ? 'Items you use have a newer version. Nothing changes until a reviewer accepts.' : 'Everything you use is on its latest version.'}</p>
          </div>
          {pending > 0 && (
            <Link to="/admin/library/releases?status=staged" className="mt-4 flex items-center gap-3 rounded-lg bg-watch-bg px-4 py-3 text-watch hover:brightness-95">
              <AlertTriangle className="size-5" /><b>{pending} release{pending === 1 ? '' : 's'} waiting for review</b><ArrowRight className="ml-auto size-4" />
            </Link>
          )}
        </Panel>
      </div>

      <Async q={q}>{(d) => d.sources.length === 0 ? <Card><EmptyState icon={BookOpen} title="No sources yet" /></Card> : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" data-testid="library-sources">
          {d.sources.map((s) => <SourceCard key={s.key} s={s} />)}
        </div>
      )}</Async>
    </div>
  )
}

function SourceCard({ s }: { s: Source }) {
  const qc = useQueryClient()
  const { can } = useAuth()
  const file = useRef<HTMLInputElement>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const m = sourceMeta(s.key)
  const st = SOURCE_STATE[sourceState(s)]
  const done = (text: string) => { setMsg(text); qc.invalidateQueries({ queryKey: [...LIB] }) }
  const check = useMutation({ mutationFn: () => post(`/library/sources/${s.key}/check`), onSuccess: () => done('Check queued. The worker runs it shortly.') })
  const upload = useMutation({
    mutationFn: (f: File) => { const fd = new FormData(); fd.append('file', f); return api<{ release?: { status?: string; version?: string } }>(`/library/sources/${s.key}/upload`, { method: 'POST', body: fd }) },
    onSuccess: (r: { release?: { status?: string; version?: string } }) =>
      done(r.release?.status === 'published' ? `Version ${r.release.version ?? ''} published` : 'Uploaded. A release is waiting for review.'),
  })
  const err = check.error ?? upload.error
  const canEdit = can('platform', 'edit') && canCheck(s)
  const canUpload = can('platform', 'approve') && takesUploads(s)
  return (
    <Card className="flex flex-col overflow-hidden" data-testid="source-card">
      <div className="flex items-center gap-3 border-b border-line p-4">
        <span className="inline-flex size-9 items-center justify-center rounded-lg" style={{ background: `${m.hex}14`, color: m.hex }}><m.icon className="size-[18px]" /></span>
        <div className="min-w-0 flex-1 leading-tight">
          <div className="truncate text-[15px] font-semibold">{m.short}</div>
          <div className="truncate text-[12.5px] text-text3">{s.publisher ?? s.name}</div>
        </div>
        {s.url && <a href={s.url} target="_blank" rel="noreferrer" className="rounded-lg p-1.5 text-text3 hover:bg-mist hover:" aria-label="Open publisher site"><ExternalLink className="size-4" /></a>}
      </div>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2"><StatusChip status={st.status} icon={st.icon}>{st.label}</StatusChip>
          {pendingReleases(s) > 0 && <StatusChip status="watch" icon={ListChecks}>{pendingReleases(s)} to review</StatusChip>}
          {checkQueued(s) && <StatusChip status="info" icon={Clock}>Check queued</StatusChip>}
          {s.kind === 'clinical' && <span className="inline-flex h-7 items-center rounded-md bg-[#FAF0F4] px-2 text-[12.5px] font-semibold text-[#8E3A5C]">Clinician-reviewed</span>}</div>
        <div className="grid grid-cols-3 gap-2 text-center">
          <Fact icon={BadgeCheck} label="Version" value={s.version ?? '—'} />
          <Fact icon={Database} label="Items" value={sourceItems(s).toLocaleString('en-IN')} />
          <Fact icon={Clock} label="Checked" value={ago(s.last_checked_at)} />
        </div>
        {s.last_error && <p className="rounded-lg bg-critical-bg px-3 py-2 text-[13px] text-critical">{s.last_error}</p>}
        {msg && !err && <p className="rounded-lg bg-good-bg px-3 py-2 text-[13px] text-good">{msg}</p>}
        {err && <p className="rounded-lg bg-critical-bg px-3 py-2 text-[13px] text-critical">{err.message}</p>}
        {(canEdit || canUpload) && (
          <div className="mt-auto flex flex-wrap gap-2 border-t border-line pt-3">
            {canEdit && <Button size="sm" variant="secondary" icon={RotateCw} loading={check.isPending} onClick={() => check.mutate()}>Check now</Button>}
            {canUpload && <>
              <Button size="sm" variant="ghost" icon={Upload} loading={upload.isPending} onClick={() => file.current?.click()}>Upload release</Button>
              <input ref={file} type="file" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) upload.mutate(f); e.target.value = '' }} />
            </>}
          </div>
        )}
      </div>
    </Card>
  )
}

function Fact({ icon: Icon, label, value }: { icon: typeof Clock; label: string; value: string }) {
  return (
    <div className="rounded-lg bg-mist px-2 py-2">
      <Icon className="mx-auto size-4 text-text3" />
      <div className="mt-0.5 truncate text-[14px] font-semibold" title={value}>{value}</div>
      <div className="text-[11.5px] text-text3">{label}</div>
    </div>
  )
}
