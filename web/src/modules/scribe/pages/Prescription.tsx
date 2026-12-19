import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CalendarDays, CheckCircle2, FlaskConical, MessageSquareText, Pill, Plus, Search, ShieldAlert, Trash2, X } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApprovalBar, Async, Avatar, BackLink, Button, Card, Input, Modal, Panel, SourceChip, StatusChip, clsx } from '../../../components/ui'
import { api, del, patch, post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { fmtDate, fmtTime } from '../../../lib/format'
import { Spoken, StepHeader, type Part, type Patient } from '../lib'

type Form = { id: string; generic_name: string; form: string | null }
type Item = { id: string; medicine_as_spoken: string; match_state: string; formulary: Form | null; strength: string | null; frequency: string | null
  duration: string | null; source: { label: string; text: string } | null; suggestions: (Form & { score: number })[] }
export type Rx = { id: string; status: string; patient: Patient; started_at: string; items: Item[]
  investigations: { id: string; test_name: string; source_label: string }[]; follow_up_on: string | null
  follow_up_source: { said: string; parts: Part[]; label: string; unclear: boolean } | null; advice: string[]
  interactions: { between: string[]; severity: 'critical' | 'watch'; message: string }[]; counts: { matched: number; to_check: number } }

const FORM_HEX: Record<string, string> = { tablet: '#14B8A6', syrup: '#EC4899', capsule: '#8B5CF6', gel: '#F59E0B', inhaler: '#0EA5E9', injection: '#F43F5E', sachet: '#22C55E', drops: '#6366F1' }

export function Prescription() {
  const { id = '' } = useParams()
  const q = useQuery({ queryKey: ['scribe', 'rx', id], queryFn: () => api<Rx>(`/scribe/notes/${id}/prescription`) })
  return (
    <div className="space-y-5">
      <BackLink to={`/scribe/note/${id}`} label="the note" />
      <Async q={q}>{(d) => <Body d={d} noteId={id} />}</Async>
    </div>
  )
}

function Body({ d, noteId }: { d: Rx; noteId: string }) {
  const nav = useNavigate()
  const qc = useQueryClient()
  const { me } = useAuth()
  const [pick, setPick] = useState<Item | null>(null)
  const [test, setTest] = useState('')
  const [advice, setAdvice] = useState('')
  const inv = () => qc.invalidateQueries({ queryKey: ['scribe', 'rx', noteId] })
  const choose = useMutation({ mutationFn: (a: { item: string; fid?: string; keep?: boolean }) => patch(`/scribe/prescription-items/${a.item}`, { formulary_item_id: a.fid, keep_as_spoken: a.keep }), onSuccess: () => { setPick(null); inv() } })
  const rm = useMutation({ mutationFn: (i: string) => del(`/scribe/prescription-items/${i}`), onSuccess: inv })
  const addTest = useMutation({ mutationFn: () => post(`/scribe/prescriptions/${d.id}/investigations`, { test_name: test }), onSuccess: () => { setTest(''); inv() } })
  const rmTest = useMutation({ mutationFn: (t: string) => del(`/scribe/investigations/${t}`), onSuccess: inv })
  const change = useMutation({ mutationFn: (b: { follow_up_on?: string; advice?: string[] }) => patch(`/scribe/prescriptions/${d.id}`, b), onSuccess: () => { setAdvice(''); inv() } })
  const confirm = useMutation({ mutationFn: () => post(`/scribe/notes/${noteId}/confirm-prescription`), onSuccess: () => { qc.invalidateQueries({ queryKey: ['scribe'] }); nav(`/scribe/note/${noteId}/sign`) } })
  const signed = d.status === 'signed'

  return (
    <>
      <div className="flex flex-wrap items-center gap-4">
        <Avatar name={d.patient.name} size={48} />
        <div className="flex-1 min-w-[220px]">
          <h1 className="text-[26px] leading-8">Prescription draft · {d.patient.name}, {d.patient.age}</h1>
          <div className="text-[13.5px] text-text2">Only from what you said at {fmtTime(d.started_at)} · anything not said is left empty</div>
        </div>
        <StepHeader step={1} />
      </div>

      {d.interactions.length > 0 && (
        <div className="grid gap-2 md:grid-cols-2">
          {d.interactions.map((w) => (
            <Card key={w.between.join()} className="flex items-center gap-3 p-3.5" style={w.severity === 'critical' ? { background: '#FFF1F3', borderColor: '#FDA4AF' } : { background: '#FFFBEB', borderColor: '#FCD34D' }}>
              <span className={clsx('inline-flex size-10 shrink-0 items-center justify-center rounded-xl text-white', w.severity === 'critical' ? 'bg-critical' : 'bg-[#F59E0B]')}><ShieldAlert className="size-5" /></span>
              <div className="min-w-0"><div className="flex flex-wrap items-center gap-1.5 font-semibold">{w.between.map((b, i) => <span key={b} className="contents">{i > 0 && <span className="text-text3">+</span>}<span>{b}</span></span>)}</div>
                <div className="text-[13px] text-text2">{w.message}</div></div>
            </Card>
          ))}
        </div>
      )}

      <Panel title="Medicines" color="scribe" icon={Pill}
        action={<div className="flex gap-2"><StatusChip status="good">{d.counts.matched} matched</StatusChip>{d.counts.to_check > 0 && <StatusChip status="watch" icon={AlertTriangle}>{d.counts.to_check} to check</StatusChip>}</div>}>
        <div className="space-y-2">
          {d.items.length === 0 && <div className="rounded-xl border border-dashed border-line p-4 text-center text-text3">No medicine was spoken</div>}
          {d.items.map((i) => {
            const um = i.match_state === 'unmatched'
            const f = i.formulary?.form ?? (i.medicine_as_spoken.toLowerCase().includes('syrup') ? 'syrup' : 'tablet')
            return (
              <div key={i.id} className={clsx('rounded-2xl border-2 p-3', um ? 'border-watch/60 bg-[#FFFBEB]' : 'border-line')}>
                <div className="flex flex-wrap items-center gap-3">
                  <span className="inline-flex size-10 items-center justify-center rounded-xl text-white" style={{ background: FORM_HEX[f] ?? '#14B8A6' }}><Pill className="size-5" /></span>
                  <div className="min-w-[160px] flex-1">
                    <div className="font-semibold text-[15px]">{i.formulary ? i.formulary.generic_name : i.medicine_as_spoken}</div>
                    <div className="text-[12.5px] text-text3">{f}{um ? ' · written as heard' : i.medicine_as_spoken !== i.formulary?.generic_name ? ` · said “${i.medicine_as_spoken}”` : ''}</div>
                  </div>
                  <Cell label="Strength" v={i.strength ?? '[DOSE]'} />
                  <Cell label="How often" v={i.frequency ?? '[DOSE]'} />
                  <Cell label="How long" v={i.duration ?? '—'} />
                  {um ? <StatusChip status="watch" icon={AlertTriangle}>Check this</StatusChip> : <StatusChip status="good" icon={CheckCircle2}>{i.match_state === 'chosen_by_doctor' ? 'Chosen' : 'Matched'}</StatusChip>}
                  {i.source && <SourceChip>{i.source.label}</SourceChip>}
                  {!signed && <button type="button" onClick={() => rm.mutate(i.id)} className="inline-flex size-8 cursor-pointer items-center justify-center rounded-lg text-text3 hover:bg-mist hover:text-critical"><Trash2 className="size-4" /></button>}
                </div>
                {um && !signed && (
                  <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl bg-white p-3">
                    <span className="text-[13.5px]"><b>“{i.medicine_as_spoken}”</b> is not in the clinic formulary</span>
                    <div className="ml-auto flex flex-wrap gap-2">
                      {i.suggestions[0] && <Button size="sm" loading={choose.isPending} onClick={() => choose.mutate({ item: i.id, fid: i.suggestions[0].id })} className="!bg-[#14B8A6]">Use {i.suggestions[0].generic_name} {i.suggestions[0].form}</Button>}
                      <Button size="sm" variant="secondary" icon={Search} onClick={() => setPick(i)}>Pick another</Button>
                      <Button size="sm" variant="ghost" onClick={() => choose.mutate({ item: i.id, keep: true })}>Keep as spoken</Button>
                    </div>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </Panel>

      <div className="grid gap-5 lg:grid-cols-3">
        <Panel title="Tests" color="scribe" icon={FlaskConical}>
          <div className="flex flex-wrap gap-2">
            {d.investigations.map((t) => (
              <span key={t.id} className="inline-flex h-9 items-center gap-2 rounded-xl bg-[#E0F4FE] pl-3 pr-1 text-[13.5px] font-semibold text-[#0369a1]">
                {t.test_name}<span className="text-[11.5px] font-medium text-text3">{t.source_label}</span>
                {!signed && <button type="button" onClick={() => rmTest.mutate(t.id)} className="inline-flex size-7 cursor-pointer items-center justify-center rounded-lg hover:bg-white"><X className="size-3.5" /></button>}
              </span>
            ))}
          </div>
          {!signed && <div className="mt-3 flex gap-2"><Input value={test} placeholder="Add a test" onChange={(e) => setTest(e.target.value)} /><Button size="sm" icon={Plus} disabled={!test} onClick={() => addTest.mutate()}>Add</Button></div>}
        </Panel>
        <Panel title="Follow-up" color="scribe" icon={CalendarDays}>
          <Input type="date" disabled={signed} value={d.follow_up_on ?? ''} onChange={(e) => change.mutate({ follow_up_on: e.target.value })} className={clsx(!d.follow_up_on && 'border-watch')} />
          {!d.follow_up_on && <div className="mt-1 text-[13px] text-watch font-semibold">Date not heard clearly · choose it</div>}
          {d.follow_up_on && <div className="mt-1 text-[13px] text-text2">{fmtDate(d.follow_up_on)}</div>}
          {d.follow_up_source && (
            <div className="mt-3 rounded-xl bg-mist p-3 text-[14px]">
              <div className="mb-1 flex items-center gap-2 text-[12px] text-text3">You said <SourceChip>{d.follow_up_source.label}</SourceChip></div>
              “<Spoken parts={d.follow_up_source.parts} />”
            </div>
          )}
        </Panel>
        <Panel title="Advice" color="scribe" icon={MessageSquareText}>
          {d.advice.length ? <ul className="space-y-1">{d.advice.map((a) => <li key={a} className="text-[14px]">• {a}</li>)}</ul>
            : <div className="rounded-xl border border-dashed border-line p-3 text-[13px] text-text3">No advice was spoken, so this is empty</div>}
          {!signed && <div className="mt-3 flex gap-2"><Input value={advice} placeholder="Type advice" onChange={(e) => setAdvice(e.target.value)} /><Button size="sm" icon={Plus} disabled={!advice} onClick={() => change.mutate({ advice: [...d.advice, advice] })}>Add</Button></div>}
        </Panel>
      </div>

      {!signed && me && (
        <ApprovalBar who={me.full_name} role={d.counts.to_check ? `${d.counts.to_check} medicine still marked · nothing is issued yet` : 'nothing is issued at this step'}
          primary="Confirm and go to sign" loading={confirm.isPending} onPrimary={() => confirm.mutate()} onSendBack={() => nav(`/scribe/note/${noteId}`)} />
      )}
      {pick && <PickModal item={pick} onClose={() => setPick(null)} onPick={(fid) => choose.mutate({ item: pick.id, fid })} />}
    </>
  )
}

const Cell = ({ label, v }: { label: string; v: string }) => (
  <div className="w-[140px]"><div className="text-[11.5px] text-text3">{label}</div><div className="text-[13.5px] font-semibold">{v}</div></div>
)

function PickModal({ item, onClose, onPick }: { item: Item; onClose: () => void; onPick: (fid: string) => void }) {
  const [s, setS] = useState(item.medicine_as_spoken.slice(0, 4))
  const q = useQuery({ queryKey: ['scribe', 'formulary', s], queryFn: () => api<{ items: (Form & { aliases: string[] })[] }>(`/scribe/formulary?search=${encodeURIComponent(s)}&limit=12`) })
  return (
    <Modal open onClose={onClose} title={`Pick for “${item.medicine_as_spoken}”`}>
      <div className="relative mb-3"><Search className="absolute left-3 top-3 size-4 text-text3" /><Input value={s} onChange={(e) => setS(e.target.value)} className="pl-9" placeholder="Search the formulary" /></div>
      <div className="space-y-1.5">
        {q.data?.items.map((f) => (
          <button key={f.id} type="button" onClick={() => onPick(f.id)} className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-line p-2.5 text-left hover:border-[#14B8A6] hover:bg-[#F0FDFA]">
            <span className="inline-flex size-8 items-center justify-center rounded-lg text-white" style={{ background: FORM_HEX[f.form ?? ''] ?? '#14B8A6' }}><Pill className="size-4" /></span>
            <span className="flex-1"><b>{f.generic_name}</b> <span className="text-text3 text-[13px]">{f.form}</span><div className="text-[12px] text-text3">{f.aliases.join(', ')}</div></span>
          </button>
        ))}
        {q.data?.items.length === 0 && <div className="py-6 text-center text-text3">Not on the formulary</div>}
      </div>
    </Modal>
  )
}
