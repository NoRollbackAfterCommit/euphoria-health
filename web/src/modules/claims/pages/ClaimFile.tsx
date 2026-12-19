import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Camera, CheckCircle2, Eye, FileCheck2, FileX2, ListChecks, ScanEye, Send, Upload, UserRound } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Async, BackLink, Button, Card, DocumentPreview, Loading, Modal, ProgressBar, SourceChip, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { ago, fmtDateTime } from '../../../lib/format'
import { ClaimHeader, Flash, WhoChip, type Header } from '../lib'

type Doc = { id: string; doc_type: string; label: string; who: string; when: string; state: 'missing' | 'unreadable' | 'present'; document_id: string | null
  pages: number | null; added_by: string | null; added_at: string | null; note: string | null; with_ward: boolean }
type File_ = Header & { documents: Doc[]; counts: Record<string, number>; with_ward: number }
type DocView = { id: string; label: string; quality: string; pages: number; source: string; uploaded_by: string | null; received_at: string
  fields: { field_key: string; label: string; value_text: string; page_no: number; line: number | null; needs_check: boolean }[] }

const STATE = {
  missing: { label: 'Missing', icon: FileX2, color: '#F43F5E', bg: 'bg-[#FFF1F3]' },
  unreadable: { label: 'Unreadable', icon: ScanEye, color: '#EC4899', bg: 'bg-[#FDF2F8]' },
  present: { label: 'Added', icon: CheckCircle2, color: '#22C55E', bg: 'bg-white' },
}

export function ClaimFile() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const nav = useNavigate()
  const [flash, setFlash] = useState<string | null>(null)
  const [view, setView] = useState<string | null>(null)
  const [filter, setFilter] = useState<'all' | Doc['state']>('all')
  const q = useQuery({ queryKey: ['claims', 'file', id], queryFn: () => api<File_>(`/claims/${id}`) })
  const done = (m: string) => { setFlash(m); qc.invalidateQueries({ queryKey: ['claims'] }); setTimeout(() => setFlash(null), 3500) }
  const ask = useMutation({ mutationFn: (d: Doc) => post<{ already?: boolean }>(`/claims/${id}/documents/${d.id}/request`, {}),
    onSuccess: (r, d) => done(r.already ? `${d.label}: already with the ward` : `Ward nurse asked for ${d.label.toLowerCase()}`) })
  const check = useMutation({ mutationFn: () => post(`/claims/${id}/check`), onSuccess: () => { qc.invalidateQueries({ queryKey: ['claims'] }); nav(`/claims/${id}/check`) } })

  return (
    <div className="space-y-5">
      <BackLink to="/claims" label="claims queue" />
      <Async q={q}>{(f) => {
        const present = f.counts.present ?? 0
        const docs = f.documents.filter((d) => filter === 'all' || d.state === filter)
        return (
          <>
            <ClaimHeader h={f} />
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Tile icon={FileCheck2} color="#22C55E" value={`${present}/${f.counts.all}`} label="documents in" bar={{ v: present, m: f.counts.all }} />
              <Tile icon={FileX2} color="#F43F5E" value={f.counts.missing ?? 0} label="missing" onClick={() => setFilter('missing')} active={filter === 'missing'} />
              <Tile icon={ScanEye} color="#EC4899" value={f.counts.unreadable ?? 0} label="cannot be read" onClick={() => setFilter('unreadable')} active={filter === 'unreadable'} />
              <Tile icon={Camera} color="#8B5CF6" value={f.with_ward} label="with the ward" />
            </div>
            <Flash msg={flash} />

            <Card className="overflow-hidden">
              <div className="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3">
                <span className="font-heading text-[18px]">Checklist</span>
                <div className="ml-2 flex gap-1">
                  {(['all', 'missing', 'unreadable', 'present'] as const).map((k) => (
                    <button key={k} onClick={() => setFilter(k)} className={clsx('h-7 rounded-full px-3 text-[12.5px] font-semibold', filter === k ? 'bg-[#F59E0B] text-white' : 'bg-mist text-text2')}>
                      {k === 'all' ? 'All' : STATE[k].label} {k === 'all' ? f.counts.all : f.counts[k] ?? 0}
                    </button>
                  ))}
                </div>
                <Button className="ml-auto" icon={ListChecks} loading={check.isPending} onClick={() => check.mutate()}>Run readiness check</Button>
              </div>
              <div className="divide-y divide-line">
                {docs.map((d) => <DocRow key={d.id} d={d} claimId={id} onView={() => d.document_id && setView(d.document_id)} onAsk={() => ask.mutate(d)} onDone={done} />)}
              </div>
            </Card>
          </>
        )
      }}</Async>
      <DocModal id={view} onClose={() => setView(null)} />
    </div>
  )
}

function DocRow({ d, claimId, onView, onAsk, onDone }: { d: Doc; claimId: string; onView: () => void; onAsk: () => void; onDone: (m: string) => void }) {
  const S = STATE[d.state]
  const ref = useRef<HTMLInputElement>(null)
  const up = useMutation({
    mutationFn: (f: File) => { const fd = new FormData(); fd.append('file', f); return api(`/claims/${claimId}/documents/${d.id}/upload`, { method: 'POST', body: fd }) },
    onSuccess: () => onDone(`${d.label} added`),
  })
  return (
    <div className={clsx('flex flex-wrap items-center gap-4 px-5 py-3', S.bg)}>
      <span className="inline-flex size-10 items-center justify-center rounded-xl" style={{ background: `${S.color}1F`, color: S.color }}><S.icon className="size-5" /></span>
      <div className="min-w-[200px] flex-1">
        <div className="font-semibold">{d.label}</div>
        <div className="text-[12.5px] text-text2">
          {d.state === 'present' ? <>{d.pages} page{d.pages === 1 ? '' : 's'} · {d.added_by} · {ago(d.added_at)}</> : d.note ?? `Needed ${d.when.toLowerCase()}`}
        </div>
      </div>
      <WhoChip who={d.who} />
      <span className="w-[100px] text-[12.5px] font-semibold" style={{ color: S.color }}>{S.label}</span>
      <div className="flex w-[260px] justify-end gap-2">
        {d.with_ward && <span className="inline-flex h-8 items-center gap-1 whitespace-nowrap rounded-full bg-[#EDE9FE] px-3 text-[12px] font-semibold text-[#6d28d9]"><UserRound className="size-3.5" />With ward</span>}
        {d.state !== 'present' && !d.with_ward && <Button size="sm" variant="secondary" icon={Send} onClick={onAsk}>Ask ward</Button>}
        {d.state !== 'present' && <>
          <input ref={ref} type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => e.target.files?.[0] && up.mutate(e.target.files[0])} />
          <Button size="sm" icon={Upload} loading={up.isPending} onClick={() => ref.current?.click()}>Add</Button></>}
        {d.document_id && <Button size="sm" variant="ghost" icon={Eye} onClick={onView}>View</Button>}
      </div>
    </div>
  )
}

function Tile({ icon: Icon, color, value, label, bar, onClick, active }: { icon: typeof Eye; color: string; value: React.ReactNode; label: string; bar?: { v: number; m: number }; onClick?: () => void; active?: boolean }) {
  return (
    <button onClick={onClick} className={clsx('rounded-2xl border bg-white p-4 text-left transition', active ? 'border-[#F59E0B] ring-2 ring-[#F59E0B]/30' : 'border-line', onClick && 'hover:shadow-sm')}>
      <div className="flex items-center gap-3">
        <span className="inline-flex size-11 items-center justify-center rounded-2xl text-white" style={{ background: color }}><Icon className="size-5.5" /></span>
        <div><div className="font-heading text-[26px] leading-7">{value}</div><div className="text-[12.5px] text-text2">{label}</div></div>
      </div>
      {bar && <ProgressBar className="mt-3" value={bar.v} max={bar.m} color={color} />}
    </button>
  )
}

export function DocModal({ id, onClose, highlightKey }: { id: string | null; onClose: () => void; highlightKey?: string }) {
  const q = useQuery({ queryKey: ['claims', 'doc', id], enabled: !!id, queryFn: () => api<DocView>(`/claims/documents/${id}`) })
  const [sel, setSel] = useState<string | undefined>(highlightKey)
  const f = q.data?.fields.find((x) => x.field_key === sel)
  return (
    <Modal open={!!id} onClose={onClose} wide title={q.data?.label ?? 'Document'}>
      {q.isLoading || !q.data ? <Loading /> : (
        <div className="grid gap-4 md:grid-cols-[1.2fr_1fr]">
          <div className={clsx(q.data.quality !== 'ok' && 'blur-[1.5px]')}><DocumentPreview title={`${q.data.label} · p. ${f?.page_no ?? 1} of ${q.data.pages}`} highlight={f?.line ?? undefined} color="#F59E0B" /></div>
          <div className="space-y-2">
            <div className="flex flex-wrap gap-2 text-[12.5px]">
              <span className={clsx('rounded-full px-2.5 py-1 font-semibold', q.data.quality === 'ok' ? 'bg-good-bg text-[#0c7a4d]' : 'bg-critical-bg text-critical')}>{q.data.quality === 'ok' ? 'Clear photo' : 'Hard to read'}</span>
              <span className="rounded-full bg-mist px-2.5 py-1">{q.data.pages} pages</span>
              <span className="rounded-full bg-mist px-2.5 py-1">{q.data.uploaded_by ?? q.data.source} · {fmtDateTime(q.data.received_at)}</span>
            </div>
            <div className="text-[12px] font-semibold uppercase tracking-wide text-text3">Values read</div>
            {q.data.fields.length === 0 && <div className="text-[13px] text-text3">No values read from this document.</div>}
            {q.data.fields.map((x) => (
              <button key={x.field_key + x.page_no} onClick={() => setSel(x.field_key)}
                className={clsx('flex w-full items-center gap-2 rounded-xl border px-3 py-2 text-left', sel === x.field_key ? 'border-[#F59E0B] bg-[#FFFBEB]' : 'border-line')}>
                <span className="flex-1 text-[13px] text-text2">{x.label}</span><b className="text-[14px]">{x.value_text}</b>
                <SourceChip>p. {x.page_no}</SourceChip>
              </button>
            ))}
          </div>
        </div>
      )}
    </Modal>
  )
}
