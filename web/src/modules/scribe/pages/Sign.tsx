import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Languages, MessageCircle, MicOff, Pill, Printer, Send, ShieldAlert, Stethoscope, Trash2, XCircle } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApprovalBar, Async, Avatar, BackLink, Button, Card, Panel, StatusChip, Toggle, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { fmtDate, fmtDateTime } from '../../../lib/format'
import { StepHeader, type Patient } from '../lib'
import type { Rx } from './Prescription'

type Preview = { id: string; status: string; patient: Patient; doctor: string; signer: string; date: string; facility: string
  sections: { key: string; title: string; lines: string[] }[]; prescription: Pick<Rx, 'items' | 'investigations' | 'follow_up_on' | 'advice' | 'interactions' | 'counts'>
  summaries: Record<string, { body: string; sent_at: string | null }>; audio_keep_days: number; recording_deleted_on_sign: boolean
  signed: { by: string; at: string; export_status: string } | null }
type SignResult = { signed_by: string; signed_at: string; export_status: string; printed: boolean; sent_to_patient: boolean; recording_deleted: boolean }

export function Sign() {
  const { id = '' } = useParams()
  const q = useQuery({ queryKey: ['scribe', 'sign', id], queryFn: () => api<Preview>(`/scribe/notes/${id}/sign-preview`) })
  return (
    <div className="space-y-5">
      <BackLink to={`/scribe/note/${id}/prescription`} label="the prescription" />
      <Async q={q}>{(d) => <Body d={d} id={id} />}</Async>
    </div>
  )
}

function Body({ d, id }: { d: Preview; id: string }) {
  const { me } = useAuth()
  const nav = useNavigate()
  const qc = useQueryClient()
  const [lang, setLang] = useState<'bn' | 'en'>('bn')
  const [send, setSend] = useState(true)
  const [print, setPrint] = useState(true)
  const [result, setResult] = useState<SignResult | null>(null)
  const sign = useMutation({ mutationFn: () => post<SignResult>(`/scribe/notes/${id}/sign`, { send_to_patient: send, print }),
    onSuccess: (r) => { setResult(r); qc.invalidateQueries({ queryKey: ['scribe'] }) } })
  const back = useMutation({ mutationFn: () => post(`/scribe/notes/${id}/send-back`, { reason: 'Needs another look' }), onSuccess: () => nav(`/scribe/note/${id}`) })
  const done = result ? { by: result.signed_by, at: result.signed_at } : d.signed ? { by: d.signed.by, at: d.signed.at } : null
  const doneBar = done ? { by: done.by, at: fmtDateTime(done.at) } : null
  const rx = d.prescription

  return (
    <>
      <div className="flex flex-wrap items-center gap-4">
        <Avatar name={d.patient.name} size={48} />
        <div className="flex-1 min-w-[220px]">
          <h1 className="text-[26px] leading-8">{d.signed ? 'Signed note' : 'Sign and send'} · {d.patient.name}, {d.patient.age}</h1>
          <div className="text-[13.5px] text-text2">{d.signed ? 'Issued and locked · changes need a new note' : 'Nothing prints, sends or exports until you sign'}</div>
        </div>
        <StepHeader step={2} />
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.35fr_1fr]">
        {/* paper preview */}
        <Card className="overflow-hidden p-0 shadow-[0_18px_40px_-24px_rgba(14,22,51,.35)]">
          <div className="flex items-center gap-3 px-6 py-4 text-white" style={{ background: 'linear-gradient(120deg,#0f766e,#14B8A6 60%,#5EEAD4)' }}>
            <span className="inline-flex size-10 items-center justify-center rounded-xl bg-white/20"><Stethoscope className="size-5" /></span>
            <div className="flex-1"><div className="font-heading text-[17px]">Meghna Hospital, Kolkata</div><div className="text-[12.5px] text-white/80">{d.facility}</div></div>
            <div className="text-right text-[12.5px]"><div>{fmtDate(d.date)}</div><div className="text-white/80">{d.doctor}</div></div>
          </div>
          <div className="space-y-4 px-6 py-5">
            <div className="flex flex-wrap gap-x-6 gap-y-1 rounded-xl bg-mist px-3 py-2 text-[13.5px]">
              <span><b>{d.patient.name}</b></span><span>{d.patient.age} y{d.patient.sex ? ` · ${d.patient.sex}` : ''}</span>{d.patient.mrn && <span className="text-text3">{d.patient.mrn}</span>}
            </div>
            {d.sections.map((s) => (
              <div key={s.key}>
                <div className="mb-1 text-[11.5px] font-bold uppercase tracking-wider text-[#0f766e]">{s.title}</div>
                <ul className="space-y-0.5 text-[14px]">{s.lines.map((l) => <li key={l}>• {l}</li>)}</ul>
              </div>
            ))}
            <div>
              <div className="mb-1.5 flex items-center gap-1.5 text-[11.5px] font-bold uppercase tracking-wider text-[#0f766e]"><Pill className="size-3.5" />℞ Medicines</div>
              <div className="divide-y divide-line rounded-xl border border-line">
                {rx.items.map((i, n) => (
                  <div key={i.id} className="flex flex-wrap items-center gap-3 px-3 py-2 text-[14px]">
                    <span className="inline-flex size-6 items-center justify-center rounded-full bg-[#DCFAF5] text-[12px] font-bold text-[#0f766e]">{n + 1}</span>
                    <span className="flex-1 font-semibold">{i.formulary?.generic_name ?? i.medicine_as_spoken}{!i.formulary && <span className="ml-1 text-[12px] font-medium text-watch">(as spoken)</span>}</span>
                    <span className="text-text2">{i.strength ?? '[DOSE]'} · {i.frequency ?? '[DOSE]'} · {i.duration ?? '—'}</span>
                  </div>
                ))}
              </div>
            </div>
            {rx.investigations.length > 0 && <div className="text-[14px]"><b className="text-[#0f766e]">Tests:</b> {rx.investigations.map((t) => t.test_name).join(', ')}</div>}
            <div className="flex flex-wrap gap-4 text-[14px]">
              <span><b className="text-[#0f766e]">Follow-up:</b> {rx.follow_up_on ? fmtDate(rx.follow_up_on) : <span className="text-watch font-semibold">not set</span>}</span>
              {rx.advice.length > 0 && <span><b className="text-[#0f766e]">Advice:</b> {rx.advice.join('; ')}</span>}
            </div>
            <div className="flex items-end justify-between border-t border-dashed border-line pt-4">
              <div className="text-[12px] text-text3">Emergency: [PHONE]</div>
              <div className="text-right">
                {done ? <><div className="font-heading text-[18px] text-[#0f766e]" style={{ fontStyle: 'italic' }}>{done.by}</div><div className="text-[12px] text-text3">Signed {fmtDateTime(done.at)}</div></>
                  : <><div className="h-7 w-44 border-b-2 border-text3/40" /><div className="text-[12px] text-text3">{d.signer}</div></>}
              </div>
            </div>
          </div>
        </Card>

        <div className="space-y-4">
          {rx.interactions.map((w) => (
            <Card key={w.between.join()} className="flex items-center gap-3 p-3" style={w.severity === 'critical' ? { background: '#FFF1F3', borderColor: '#FDA4AF' } : { background: '#FFFBEB', borderColor: '#FCD34D' }}>
              <ShieldAlert className={clsx('size-5 shrink-0', w.severity === 'critical' ? 'text-critical' : 'text-watch')} />
              <div className="text-[13.5px]"><b>{w.between.join(' + ')}</b> · {w.message}</div>
            </Card>
          ))}

          <Panel title="Patient summary" color="scribe" icon={Languages}
            action={<div className="flex rounded-full bg-mist p-0.5">{(['bn', 'en'] as const).map((l) => (
              <button key={l} type="button" onClick={() => setLang(l)} className={clsx('h-7 cursor-pointer rounded-full px-3 text-[12.5px] font-semibold', lang === l ? 'bg-[#14B8A6] text-white' : 'text-text2')}>{l === 'bn' ? 'বাংলা' : 'English'}</button>))}</div>}>
            <div className="rounded-2xl rounded-tl-md bg-[#DCF8C6] p-3.5 text-[14.5px] leading-6 shadow-sm">{d.summaries[lang]?.body ?? '—'}</div>
            <div className="mt-2 flex items-center gap-1.5 text-[12px] text-text3"><MessageCircle className="size-3.5 text-[#22C55E]" />Goes by WhatsApp to the patient's number</div>
          </Panel>

          {d.signed && !result && (
            <Card className="space-y-2 p-4">
              <Res ok label={`Signed by ${d.signed.by}`} />
              <Res ok={d.signed.export_status === 'sent'} label={d.signed.export_status === 'sent' ? 'Saved to clinic software' : 'Not in clinic software yet'} />
              {d.recording_deleted_on_sign && <Res ok label="Recording deleted" />}
            </Card>
          )}
          {!d.signed && <Panel title="After signing" color="scribe" icon={Send}>
            <div className="space-y-3">
              <Row icon={Printer} hex="#8B5CF6" label="Print at the desk"><Toggle checked={print} onChange={setPrint} /></Row>
              <Row icon={MessageCircle} hex="#22C55E" label="Send summary to patient"><Toggle checked={send} onChange={setSend} /></Row>
              <Row icon={d.recording_deleted_on_sign ? Trash2 : MicOff} hex="#F43F5E" label={d.recording_deleted_on_sign ? 'Recording deleted on sign' : `Recording kept ${d.audio_keep_days} days`}>
                <StatusChip status="neutral">Clinic setting</StatusChip>
              </Row>
            </div>
          </Panel>}

          {result && (
            <Card className="space-y-2 p-4">
              <Res ok label="Signed" />
              {result.printed && <Res ok label="Sent to printer" />}
              {result.sent_to_patient && <Res ok label="Summary sent to patient" />}
              <Res ok={result.export_status === 'sent'} label={result.export_status === 'sent' ? 'Saved to clinic software' : 'Clinic software did not answer · retry from Signed notes'} />
              {result.recording_deleted && <Res ok label="Recording deleted" />}
              <div className="flex gap-2 pt-1"><Button size="sm" onClick={() => nav('/scribe')}>Next patient</Button>
                {result.export_status !== 'sent' && <Button size="sm" variant="secondary" onClick={() => nav('/scribe/signed?export=failed')}>Signed notes</Button>}</div>
            </Card>
          )}
        </div>
      </div>

      {me && (
        <ApprovalBar who={me.full_name} role="doctor · your signature issues this prescription" primary={`Sign as ${me.full_name}`}
          loading={sign.isPending} onPrimary={() => sign.mutate()} onSendBack={() => back.mutate()} done={doneBar} />
      )}
      {sign.error && <div className="text-critical text-[14px]">{(sign.error as Error).message}</div>}
    </>
  )
}

function Row({ icon: Icon, hex, label, children }: { icon: typeof Printer; hex: string; label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-3">
      <span className="inline-flex size-9 items-center justify-center rounded-xl text-white" style={{ background: hex }}><Icon className="size-4.5" /></span>
      <span className="flex-1 text-[14px] font-semibold">{label}</span>{children}
    </div>
  )
}
const Res = ({ ok, label }: { ok: boolean; label: string }) => (
  <div className="flex items-center gap-2 text-[14px]">{ok ? <CheckCircle2 className="size-5 text-good" /> : <XCircle className="size-5 text-critical" />}{label}</div>
)
