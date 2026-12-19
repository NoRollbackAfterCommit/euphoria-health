import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CircleDashed, FileSearch, Pause, Play, ShieldCheck, Square } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Async, Avatar, BackLink, Button, Card, LocalAIBadge, Panel, StatusChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtTime } from '../../../lib/format'
import { Bubble, LiveWave, clock, type Patient, type Section, type Segment } from '../lib'

type C = { id: string; status: string; patient: Patient; doctor: string; started_at: string; elapsed_s: number; languages: string[]; note_id: string | null
  consent: { language: string; at: string }; transcript: Segment[]; sections: Section[] }

export function Live() {
  const { id = '' } = useParams()
  const q = useQuery({ queryKey: ['scribe', 'consultation', id], queryFn: () => api<C>(`/scribe/consultations/${id}`), refetchInterval: 4000 })
  return (
    <div className="space-y-5">
      <BackLink to="/scribe" label="today's consultations" />
      <Async q={q}>{(d) => <Body d={d} />}</Async>
    </div>
  )
}

function Body({ d }: { d: C }) {
  const nav = useNavigate()
  const qc = useQueryClient()
  const [paused, setPaused] = useState(false)
  const [secs, setSecs] = useState(d.elapsed_s)
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { if (paused || d.status !== 'recording') return; const t = setInterval(() => setSecs((s) => s + 1), 1000); return () => clearInterval(t) }, [paused, d.status])
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [d.transcript.length])
  const rec = useMutation({ mutationFn: (action: string) => post<{ status: string; note_id?: string }>(`/scribe/consultations/${d.id}/recording`, { action, duration_s: secs }),
    onSuccess: (r, action) => {
      if (action === 'pause') setPaused(true)
      if (action === 'resume') setPaused(false)
      if (action === 'stop') { qc.invalidateQueries({ queryKey: ['scribe'] }); nav(`/scribe/note/${r.note_id}`) }
    } })
  const recording = d.status === 'recording'
  return (
    <>
      <div className="relative overflow-hidden rounded-[20px] bg-gradient-to-br from-[#042f2e] via-[#0f766e] to-[#0e7490] p-6 text-white">
        <div className="flex flex-wrap items-center gap-5">
          <Avatar name={d.patient.name} size={52} />
          <div className="min-w-[180px]">
            <div className="font-heading text-[22px]">{d.patient.name}, {d.patient.age}</div>
            <div className="flex items-center gap-2 text-[13px] text-white/80">
              {recording && !paused ? <><span className="size-2.5 animate-pulse rounded-full bg-[#F43F5E]" />Listening</> : recording ? 'Paused' : 'Recording ended'}
            </div>
          </div>
          <div className="font-heading text-[52px] leading-none tabular-nums text-[#5EEAD4]">{clock(secs)}</div>
          <div className="min-w-[200px] flex-1"><LiveWave live={recording && !paused} height={60} /></div>
          {recording && (
            <div className="flex gap-2">
              <Button variant="secondary" icon={paused ? Play : Pause} onClick={() => rec.mutate(paused ? 'resume' : 'pause')}>{paused ? 'Resume' : 'Pause'}</Button>
              <Button icon={Square} loading={rec.isPending && rec.variables === 'stop'} onClick={() => rec.mutate('stop')} className="!bg-[#F43F5E] hover:!bg-[#e11d48]">Stop and draft the note</Button>
            </div>
          )}
        </div>
        <div className="mt-4 flex flex-wrap gap-2 text-[12.5px]">
          <span className="inline-flex h-7 items-center gap-1.5 rounded-full bg-white/15 px-2.5 font-semibold"><ShieldCheck className="size-4" />Consent recorded · {fmtTime(d.consent.at)}</span>
          <span className="inline-flex h-7 items-center gap-1.5 rounded-full bg-white/15 px-2.5 font-semibold">বাংলা · हिंदी · English together</span>
          <LocalAIBadge label="Speech runs on the clinic server" />
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <Panel title="What is being said" color="scribe" icon={FileSearch} bodyClass="max-h-[620px] space-y-3 overflow-y-auto pr-1">
          {d.transcript.map((s) => <Bubble key={s.id} s={s} />)}
          {recording && !paused && (
            <div className="flex justify-start"><div className="flex items-center gap-1 rounded-2xl bg-mist px-4 py-3">
              {[0, 1, 2].map((i) => <span key={i} className="size-2 animate-bounce rounded-full bg-[#14B8A6]" style={{ animationDelay: `${i * 120}ms` }} />)}
            </div></div>
          )}
          <div ref={end} />
        </Panel>
        <div className="space-y-3">
          {d.sections.map((s) => (
            <Card key={s.key} className={s.lines.length ? 'p-4' : 'border-dashed bg-transparent p-4'}>
              <div className="flex items-center gap-2">
                <span className={`inline-flex size-7 items-center justify-center rounded-lg ${s.lines.length ? 'bg-[#14B8A6] text-white' : 'bg-mist text-text3'}`}>
                  {s.lines.length ? s.lines.length : <CircleDashed className="size-4" />}
                </span>
                <b>{s.title}</b>
                {!s.lines.length && <span className="text-[13px] text-text3">Nothing said yet</span>}
              </div>
              {s.lines.length > 0 && (
                <ul className="mt-2 space-y-1.5">
                  {s.lines.map((l) => (
                    <li key={l.id} className="flex items-start gap-2 text-[14px] animate-rise">
                      <span className="mt-2 size-1.5 shrink-0 rounded-full bg-[#14B8A6]" />{l.text}
                      {l.source_label && <span className="ml-auto shrink-0 text-[12px] text-text3">{l.source_label}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          ))}
          {!recording && d.note_id && <StatusChip status="good">Draft ready to check</StatusChip>}
        </div>
      </div>
    </>
  )
}
