import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Archive, CheckCircle2, Mic, PenLine, Play, ShieldCheck, Stethoscope, Volume2, X } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Avatar, Button, Card, Chip, DarkPanel, EmptyState, LocalAIBadge, ModuleHero, Modal, Panel, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtTime } from '../../../lib/format'
import { LiveWave, STATE, StateChip, clock, type Patient } from '../lib'

type Item = {
  id: string | null; encounter_id?: string; state: string; time: string; patient: Patient; doctor: string; complaint: string | null; note_id: string | null
  why: string; unmatched: number; unclear: number; follow_up_missing: boolean; duration_s?: number | null; signed_at?: string | null
  consent_language?: string | null; consent_at?: string | null; recording_held: boolean
}
type Res = { counts: Record<string, number>; items: Item[]; next: Item | null; live: Item | null; held_recordings: { id: string; patient: string; duration_s: number }[]; room: string }

const WHY: Record<string, string> = {
  ask_consent: 'Ask for consent first', listening: 'Listening now', medicine_not_in_formulary: 'A medicine is not in the formulary',
  follow_up_unclear: 'Follow-up date not heard clearly', words_unclear: 'Some words not heard clearly', read_and_sign: 'Nothing marked · read and sign',
  sent: 'Sent to clinic software', export_failed: 'Could not be sent',
}

export function Today() {
  const nav = useNavigate()
  const [state, setState] = useState('all')
  const [consentFor, setConsentFor] = useState<Item | null>(null)
  const q = useQuery({ queryKey: ['scribe', 'today'], queryFn: () => api<Res>('/scribe/today'), refetchInterval: 15000 })
  const open = (i: Item) => {
    if (i.state === 'not_started') return setConsentFor(i)
    if (i.state === 'recording') return nav(`/scribe/live/${i.id}`)
    if (i.state === 'needs_check') return nav(`/scribe/note/${i.note_id}`)
    if (i.state === 'draft_ready') return nav(`/scribe/note/${i.note_id}/sign`)
    return nav(i.state === 'signed_not_sent' ? '/scribe/signed?export=failed' : `/scribe/note/${i.note_id}/sign`)
  }
  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => (
        <>
          <ModuleHero module="scribe" icon={Mic} title="Today's consultations"
            subtitle={`${d.room} · nothing is issued until you sign`}
            actions={d.next && <Button variant="secondary" icon={Mic} onClick={() => setConsentFor(d.next)}>Start a consultation</Button>}
            stats={[
              { label: 'Needs your check', value: d.counts.needs_check ?? 0, icon: PenLine },
              { label: 'Draft ready', value: d.counts.draft_ready ?? 0, icon: Stethoscope },
              { label: 'Signed', value: d.counts.signed_all ?? 0, icon: CheckCircle2 },
              { label: 'Recording now', value: d.counts.recording ?? 0, icon: Mic },
            ]} />
          <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
            <div className="space-y-3">
              <div className="flex flex-wrap gap-2">
                {['all', 'needs_check', 'draft_ready', 'recording', 'signed'].map((s) => (
                  <Chip key={s} color="scribe" active={state === s} onClick={() => setState(s)} icon={s === 'all' ? undefined : STATE[s].icon}>
                    {s === 'all' ? 'All' : STATE[s].label} {s === 'signed' ? d.counts.signed_all ?? 0 : d.counts[s] ?? 0}
                  </Chip>
                ))}
              </div>
              {d.items.filter((i) => state === 'all' || i.state === state || (state === 'signed' && i.state === 'signed_not_sent')).map((i) => {
                const m = STATE[i.state]
                const cta = { not_started: 'Start', recording: 'Open', needs_check: 'Check note', draft_ready: 'Read and sign', signed: 'View note', signed_not_sent: 'See why' }[i.state] ?? 'Open'
                return (
                  <div key={i.id ?? i.encounter_id} onClick={() => open(i)}
                    className="flex cursor-pointer items-center gap-4 rounded-2xl border border-line bg-white p-3 pr-4 transition hover:-translate-y-px hover:shadow-[0_8px_20px_-12px_rgba(14,22,51,.3)]">
                    <div className="flex w-16 shrink-0 flex-col items-center rounded-xl py-2" style={{ background: m.tint, color: m.hex }}>
                      <m.icon className="size-5" /><span className="mt-0.5 text-[13px] font-bold tabular-nums">{fmtTime(i.time).replace(/ (am|pm)/, '')}</span>
                    </div>
                    <Avatar name={i.patient.name} size={40} />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2"><b className="truncate">{i.patient.name}</b><span className="text-[13px] text-text3">{i.patient.age}</span></div>
                      <div className="truncate text-[13.5px] text-text2">{i.complaint ?? (i.state === 'not_started' ? 'Next in the queue' : '—')}</div>
                    </div>
                    <div className="hidden w-[250px] shrink-0 flex-col items-start gap-1 md:flex">
                      <StateChip state={i.state} />
                      <span className={clsx('text-[12.5px]', i.state === 'signed_not_sent' ? 'text-critical font-semibold' : 'text-text3')}>
                        {i.state === 'recording' && i.duration_s ? `Listening · ${clock(i.duration_s)}` : WHY[i.why]}
                      </span>
                    </div>
                    <Button size="sm" variant={['needs_check', 'draft_ready', 'not_started'].includes(i.state) ? 'primary' : 'secondary'}
                      className={['needs_check', 'draft_ready', 'not_started'].includes(i.state) ? '!bg-[#14B8A6] hover:!bg-[#0d9488] shadow-none' : ''}>{cta}</Button>
                  </div>
                )
              })}
            </div>
            <div className="space-y-4">
              {d.live ? (
                <DarkPanel>
                  <div className="flex items-center gap-2 text-[13px] text-white/80"><span className="size-2.5 animate-pulse rounded-full bg-[#F43F5E]" />Listening now in Room 4</div>
                  <div className="mt-2 flex items-center gap-3"><Avatar name={d.live.patient.name} size={40} />
                    <div><div className="font-heading text-[18px]">{d.live.patient.name}, {d.live.patient.age}</div><div className="font-heading text-[28px] tabular-nums text-[#5EEAD4]">{clock(d.live.duration_s ?? 0)}</div></div></div>
                  <div className="my-3"><LiveWave height={44} /></div>
                  <div className="flex flex-wrap gap-2 text-[12px]">
                    <span className="inline-flex h-6 items-center gap-1 rounded-full bg-white/15 px-2"><ShieldCheck className="size-3.5" />Consent recorded {fmtTime(d.live.consent_at ?? null)}</span>
                    <span className="inline-flex h-6 items-center rounded-full bg-white/15 px-2">বাংলা · हिंदी · EN</span>
                  </div>
                  <Button className="mt-4 w-full !bg-[#14B8A6]" icon={Play} onClick={() => nav(`/scribe/live/${d.live!.id}`)}>Open the live transcript</Button>
                </DarkPanel>
              ) : <EmptyState color="scribe" icon={Mic} title="No one recording" />}
              <Panel title="Recordings on hold" color="scribe" icon={Archive} action={<LocalAIBadge label="Clinic server" />}>
                <div className="mb-3 text-[13px] text-text2">Deleted when the note is signed</div>
                <div className="space-y-2">
                  {d.held_recordings.map((h) => (
                    <div key={h.id} className="flex items-center gap-3 rounded-xl bg-mist px-3 py-2">
                      <Volume2 className="size-4 text-[#14B8A6]" /><span className="flex-1 font-semibold text-[14px]">{h.patient}</span>
                      <span className="text-[13px] tabular-nums text-text2">{clock(h.duration_s)}</span>
                    </div>
                  ))}
                  {d.held_recordings.length === 0 && <div className="text-[13px] text-text3">None held</div>}
                </div>
              </Panel>
            </div>
          </div>
        </>
      )}</Async>
      {consentFor && <ConsentModal item={consentFor} onClose={() => setConsentFor(null)} />}
    </div>
  )
}

const WORDING = {
  bn: 'এই আলাপ রেকর্ড করা হবে যাতে ডাক্তারবাবুর নোট লেখা সহজ হয়। নোটে সই হলে রেকর্ডিং মুছে দেওয়া হবে। আপনি কি রাজি?',
  en: 'This conversation will be recorded to help the doctor write the note. The recording is deleted once the note is signed. Do you agree?',
}

function ConsentModal({ item, onClose }: { item: Item; onClose: () => void }) {
  const nav = useNavigate()
  const qc = useQueryClient()
  const m = useMutation({
    mutationFn: (agreed: boolean) => post<{ status: string; id: string | null }>('/scribe/consultations', { encounter_id: item.encounter_id, agreed, language: 'bn', method: 'tap' }),
    onSuccess: (r) => { qc.invalidateQueries({ queryKey: ['scribe'] }); onClose(); if (r.id) nav(`/scribe/live/${r.id}`) },
  })
  const speak = () => { if ('speechSynthesis' in window) { const u = new SpeechSynthesisUtterance(WORDING.bn); u.lang = 'bn-IN'; speechSynthesis.speak(u) } }
  return (
    <Modal open onClose={onClose} title={`Ask ${item.patient.name} for consent`}>
      <div className="space-y-3">
        <Card className="relative bg-[#DCFAF5] p-4">
          <button type="button" onClick={speak} className="absolute right-3 top-3 inline-flex size-9 cursor-pointer items-center justify-center rounded-full bg-white text-[#14B8A6]"><Volume2 className="size-4" /></button>
          <div className="pr-10 text-[17px] leading-7">{WORDING.bn}</div>
          <div className="mt-2 text-[13px] text-text2">{WORDING.en}</div>
        </Card>
        <div className="grid grid-cols-2 gap-3">
          <Button size="lg" icon={CheckCircle2} loading={m.isPending && m.variables === true} onClick={() => m.mutate(true)} className="!bg-[#14B8A6]">Patient agreed</Button>
          <Button size="lg" variant="secondary" icon={X} loading={m.isPending && m.variables === false} onClick={() => m.mutate(false)}>Patient declined</Button>
        </div>
        <div className="text-center text-[12.5px] text-text3">Declined: nothing is recorded</div>
      </div>
    </Modal>
  )
}
