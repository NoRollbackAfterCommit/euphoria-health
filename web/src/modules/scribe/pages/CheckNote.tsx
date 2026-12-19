import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, Check, FileSearch, Headphones, Pencil, Plus, RotateCcw, Trash2, UserRound } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApprovalBar, Async, Avatar, BackLink, Button, Card, Input, SourceChip, StatusChip, clsx } from '../../../components/ui'
import { api, del, patch, post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { fmtTime } from '../../../lib/format'
import { Bubble, StepHeader, clock, type Line, type Patient, type Section, type Segment } from '../lib'

type Note = { id: string; status: string; patient: Patient; doctor: string; started_at: string; duration_s: number | null
  counts: { lines: number; to_check: number }; sections: Section[]; transcript: Segment[]; recording_available: boolean }

export function CheckNote() {
  const { id = '' } = useParams()
  const q = useQuery({ queryKey: ['scribe', 'note', id], queryFn: () => api<Note>(`/scribe/notes/${id}`) })
  return (
    <div className="space-y-5">
      <BackLink to="/scribe" label="today's consultations" />
      <Async q={q}>{(d) => <Body d={d} />}</Async>
    </div>
  )
}

function Body({ d }: { d: Note }) {
  const nav = useNavigate()
  const qc = useQueryClient()
  const { me } = useAuth()
  const first = d.sections.flatMap((s) => s.lines).find((l) => l.check) ?? d.sections.flatMap((s) => s.lines)[0]
  const [sel, setSel] = useState<Line | undefined>(first)
  const [editing, setEditing] = useState<string | null>(null)
  const [adding, setAdding] = useState<string | null>(null)
  const [text, setText] = useState('')
  const [playing, setPlaying] = useState<number | null>(null)
  const refs = useRef<Record<string, HTMLDivElement | null>>({})
  useEffect(() => { const s = sel?.sources[0]; if (s) refs.current[s]?.scrollIntoView({ block: 'center', behavior: 'smooth' }) }, [sel])
  useEffect(() => { if (playing == null) return; const t = setTimeout(() => setPlaying(null), 4000); return () => clearTimeout(t) }, [playing])
  const inv = () => qc.invalidateQueries({ queryKey: ['scribe', 'note', d.id] })
  const save = useMutation({ mutationFn: (l: Line) => patch(`/scribe/notes/${d.id}/lines/${l.id}`, { text }), onSuccess: () => { setEditing(null); inv() } })
  const add = useMutation({ mutationFn: (key: string) => post(`/scribe/notes/${d.id}/lines`, { section_key: key, text }), onSuccess: () => { setAdding(null); setText(''); inv() } })
  const remove = useMutation({ mutationFn: (l: Line) => del(`/scribe/notes/${d.id}/lines/${l.id}`), onSuccess: inv })
  const confirm = useMutation({ mutationFn: () => post(`/scribe/notes/${d.id}/confirm-note`), onSuccess: () => nav(`/scribe/note/${d.id}/prescription`) })
  const signed = d.status === 'signed'

  return (
    <>
      <div className="flex flex-wrap items-center gap-4">
        <Avatar name={d.patient.name} size={48} />
        <div className="flex-1 min-w-[220px]">
          <h1 className="text-[26px] leading-8">Check the note · {d.patient.name}, {d.patient.age}</h1>
          <div className="text-[13.5px] text-text2">Visit {fmtTime(d.started_at)} · {clock(d.duration_s ?? 0)} recorded</div>
        </div>
        <StepHeader step={0} />
      </div>
      <div className="flex flex-wrap gap-2">
        <StatusChip status="info">{d.counts.lines} lines</StatusChip>
        {d.counts.to_check > 0 ? <StatusChip status="watch" icon={AlertTriangle}>{d.counts.to_check} to check</StatusChip> : <StatusChip status="good">Nothing marked</StatusChip>}
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <div className="space-y-3">
          {d.sections.map((s) => (
            <Card key={s.key} className="p-4">
              <div className="mb-2 flex items-center gap-2">
                <span className="h-5 w-1.5 rounded-full bg-[#14B8A6]" /><b className="text-[15px]">{s.title}</b>
                {s.required && <span className="text-[11.5px] font-semibold text-text3">required</span>}
                {!signed && <Button size="sm" variant="ghost" icon={Plus} className="ml-auto" onClick={() => { setAdding(s.key); setText('') }}>Add</Button>}
              </div>
              <div className="space-y-1.5">
                {s.lines.length === 0 && <div className="rounded-xl border border-dashed border-line px-3 py-2 text-[13px] text-text3">Nothing said for this section</div>}
                {s.lines.map((l) => (
                  <div key={l.id} onClick={() => setSel(l)}
                    className={clsx('group flex cursor-pointer items-center gap-2 rounded-xl border-2 px-3 py-2 transition',
                      sel?.id === l.id ? 'border-[#14B8A6] bg-[#F0FDFA]' : l.check ? 'border-watch/40 bg-[#FFFBEB]' : 'border-transparent hover:bg-mist')}>
                    {editing === l.id ? (
                      <>
                        <Input autoFocus value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && save.mutate(l)} />
                        <Button size="sm" icon={Check} loading={save.isPending} onClick={() => save.mutate(l)} className="!bg-[#14B8A6]">Save</Button>
                      </>
                    ) : (
                      <>
                        <span className="flex-1 text-[14.5px]">{l.text}</span>
                        {l.check && <StatusChip status="watch" icon={AlertTriangle}>Check this</StatusChip>}
                        {l.edited && <span className="text-[11.5px] font-semibold text-[#0f766e]">edited</span>}
                        {l.origin === 'doctor' ? <span className="inline-flex items-center gap-1 text-[12px] text-text3"><UserRound className="size-3.5" />You</span>
                          : l.source_label && <SourceChip onClick={() => setSel(l)}>{l.source_label}</SourceChip>}
                        {!signed && <>
                          <button type="button" onClick={(e) => { e.stopPropagation(); setEditing(l.id); setText(l.text) }} className="hidden size-7 cursor-pointer items-center justify-center rounded-lg text-text3 hover:bg-white group-hover:inline-flex"><Pencil className="size-3.5" /></button>
                          <button type="button" onClick={(e) => { e.stopPropagation(); remove.mutate(l) }} className="hidden size-7 cursor-pointer items-center justify-center rounded-lg text-text3 hover:bg-white hover:text-critical group-hover:inline-flex"><Trash2 className="size-3.5" /></button>
                        </>}
                      </>
                    )}
                  </div>
                ))}
                {adding === s.key && (
                  <div className="flex gap-2"><Input autoFocus placeholder="Type a line" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && text && add.mutate(s.key)} />
                    <Button size="sm" disabled={!text} loading={add.isPending} onClick={() => add.mutate(s.key)} className="!bg-[#14B8A6]">Add</Button></div>
                )}
              </div>
            </Card>
          ))}
        </div>
        <Card className="h-fit p-4 xl:sticky xl:top-0">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <FileSearch className="size-5 text-[#14B8A6]" /><b className="text-[16px]">What was said</b>
            <div className="ml-auto flex gap-2">
              {sel?.source_ms != null && d.recording_available && <Button size="sm" variant="secondary" icon={Headphones} onClick={() => setPlaying(sel.source_ms)}>{playing != null ? `Playing ${clock(playing / 1000)}` : 'Play the source'}</Button>}
              <Button size="sm" variant="ghost" icon={RotateCcw} onClick={() => setPlaying(0)}>Listen again</Button>
            </div>
          </div>
          <div className="max-h-[640px] space-y-3 overflow-y-auto p-1">
            {d.transcript.map((s) => (
              <div key={s.id} ref={(el) => { refs.current[s.id] = el }}>
                <Bubble s={s} boxed={sel?.sources.includes(s.id)} />
              </div>
            ))}
          </div>
        </Card>
      </div>
      {!signed && me && (
        <ApprovalBar who={me.full_name} role={d.counts.to_check ? `${d.counts.to_check} line still marked · nothing is issued yet` : 'nothing is issued at this step'}
          primary="Confirm note, check prescription" loading={confirm.isPending} onPrimary={() => confirm.mutate()} />
      )}
    </>
  )
}
