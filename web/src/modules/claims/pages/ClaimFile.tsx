import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Camera, CheckCircle2, Eye, FileCheck2, FileX2, ListChecks, ScanEye, Send, Upload, UserRound } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Async, BackLink, Button, Card, ProgressBar, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { ago } from '../../../lib/format'
import { ClaimHeader, DocModal, Flash, WhoChip, type Header } from '../lib'

type Doc = { id: string; doc_type: string; label: string; who: string; when: string; state: 'missing' | 'unreadable' | 'present'; document_id: string | null
  pages: number | null; added_by: string | null; added_at: string | null; note: string | null; with_ward: boolean }
type File_ = Header & { documents: Doc[]; counts: Record<string, number>; with_ward: number }

const STATE = {
  missing: { label: 'Missing', icon: FileX2, color: '#D92D20', bg: 'bg-[#FDF2F2]' },
  unreadable: { label: 'Unreadable', icon: ScanEye, color: '#B5527A', bg: 'bg-[#FDF2F8]' },
  present: { label: 'Added', icon: CheckCircle2, color: '#17A05D', bg: 'bg-white' },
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
              <Tile icon={FileCheck2} color="#17A05D" value={`${present}/${f.counts.all}`} label="documents in" bar={{ v: present, m: f.counts.all }} />
              <Tile icon={FileX2} color="#D92D20" value={f.counts.missing ?? 0} label="missing" onClick={() => setFilter('missing')} active={filter === 'missing'} />
              <Tile icon={ScanEye} color="#B5527A" value={f.counts.unreadable ?? 0} label="cannot be read" onClick={() => setFilter('unreadable')} active={filter === 'unreadable'} />
              <Tile icon={Camera} color="#7A5AC8" value={f.with_ward} label="with the ward" />
            </div>
            <Flash msg={flash} />

            <Card className="overflow-hidden">
              <div className="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3">
                <span className="text-[15px] font-semibold">Checklist</span>
                <div className="ml-2 flex gap-1">
                  {(['all', 'missing', 'unreadable', 'present'] as const).map((k) => (
                    <button key={k} onClick={() => setFilter(k)} className={clsx('h-7 rounded-md border px-2 text-[12.5px] font-medium cursor-pointer', filter === k ? 'border-[#b8c3fb] bg-cobalt-tint text-cobalt-text' : 'border-line bg-white text-text2 hover:text-midnight')}>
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
      <span className="inline-flex size-10 items-center justify-center rounded-lg" style={{ background: `${S.color}1F`, color: S.color }}><S.icon className="size-5" /></span>
      <div className="min-w-[200px] flex-1">
        <div className="font-semibold">{d.label}</div>
        <div className="text-[12.5px] text-text2">
          {d.state === 'present' ? <>{d.pages} page{d.pages === 1 ? '' : 's'} · {d.added_by} · {ago(d.added_at)}</> : d.note ?? `Needed ${d.when.toLowerCase()}`}
        </div>
      </div>
      <WhoChip who={d.who} />
      <span className="w-[100px] text-[12.5px] font-semibold" style={{ color: S.color }}>{S.label}</span>
      <div className="flex w-[260px] justify-end gap-2">
        {d.with_ward && <span className="inline-flex h-8 items-center gap-1 whitespace-nowrap rounded-md bg-[#F0ECFA] px-2 text-[12px] font-semibold text-[#5E43A3]"><UserRound className="size-3.5" />With ward</span>}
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
    <button onClick={onClick} className={clsx('rounded-lg border bg-white p-4 text-left transition', active ? 'border-[#D48806] ring-2 ring-[#D48806]/30' : 'border-line', onClick && 'hover:shadow-sm')}>
      <div className="flex items-center gap-3">
        <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: color }}><Icon className="size-[18px]" /></span>
        <div><div className="text-[24px] font-semibold leading-8 tabular-nums">{value}</div><div className="text-[12.5px] text-text2">{label}</div></div>
      </div>
      {bar && <ProgressBar className="mt-3" value={bar.v} max={bar.m} color={color} />}
    </button>
  )
}

