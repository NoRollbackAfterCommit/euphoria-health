import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpenCheck, CheckCheck, FileText, Languages, Pause, Play, Send, ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApprovalBar, Async, Avatar, Button, Card, EmptyState, Field, LocalAIBadge, Modal, PageTitle, SourceChip, Tabs, Textarea } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { IfCan, useAuth } from '../../../lib/auth'
import { fmtDateTime, fmtTime } from '../../../lib/format'
import { chartPalette } from '../../theme'
import { LANG_LABEL, ReportStatusChip, who, type Patient, type ReportStatus } from '../lib'

type Exp = {
  report: { id: string; panel: string; status: ReportStatus; patient: Patient; checked_by: string | null; checked_at: string | null; page_count: number; tests: number; outside: number }
  languages: string[]; language: string
  explanation: { id: string; status: string; summary: string; audio_uri: string; voice_seconds: number; approved_by: string | null; approved_at: string | null } | null
  parts: { position: number; text: string; template: string | null; template_key: string | null; version: number | null; approved_by: string | null; test: string | null; source: string | null }[]
}

export function ExplanationPreview() {
  const { id = '' } = useParams()
  const { me } = useAuth()
  const qc = useQueryClient()
  const nav = useNavigate()
  const [lang, setLang] = useState<string>('bn')
  const [back, setBack] = useState(false)
  const [reason, setReason] = useState('')
  const q = useQuery({ queryKey: ['reports', 'explanation', id, lang], queryFn: () => api<Exp>(`/reports/${id}/explanation?lang=${lang}`) })
  useEffect(() => { if (q.data && !q.data.languages.includes(lang)) setLang(q.data.languages[0]) }, [q.data, lang])
  const refresh = () => qc.invalidateQueries({ queryKey: ['reports'] })
  const approve = useMutation({ mutationFn: () => post(`/reports/${id}/explanation/approve`, {}), onSuccess: () => { refresh() } })
  const sendBack = useMutation({ mutationFn: () => post(`/reports/${id}/explanation/send-back`, { reason }), onSuccess: () => { refresh(); nav('/reports') } })

  return (
    <Async q={q}>{(d) => {
      const r = d.report
      const e = d.explanation
      return (
        <div className="space-y-5 pb-4">
          <PageTitle back={{ to: '/reports', label: 'report queue' }} title="Read the message before it goes" actions={<><LocalAIBadge label="Voice made on this server" /></>} />
          <Card className="flex flex-wrap items-center gap-4 p-4">
            <Avatar name={r.patient.name} size={44} />
            <div className="flex-1">
              <div className="font-heading text-[19px]">{r.patient.name} <span className="text-[14px] text-text3">{who(r.patient)}</span></div>
              <div className="text-[13.5px] text-text2">{r.panel} · {r.tests} tests · {r.outside ? <b className="text-[#be185d]">{r.outside} outside range</b> : <b className="text-good">All in range</b>}</div>
            </div>
            <Tabs color="reports" value={lang} onChange={setLang} items={d.languages.map((l) => ({ value: l, label: LANG_LABEL[l], icon: Languages }))} />
            <ReportStatusChip status={r.status} />
          </Card>

          {!e ? <Card><EmptyState icon={FileText} color="reports" title="No explanation yet" hint="It is made once the values are confirmed." /></Card> : (
            <div className="grid gap-5 lg:grid-cols-[420px_minmax(0,1fr)]">
              <Phone d={d} />
              <Card className="p-4">
                <div className="mb-3 flex items-center gap-2"><BookOpenCheck className="size-5 text-[#8B5CF6]" /><h2 className="flex-1 text-[17px]">Approved wording used</h2></div>
                <div className="space-y-2">
                  {d.parts.map((p) => (
                    <div key={p.position} className="flex items-center gap-3 rounded-2xl border border-line px-3 py-2.5">
                      <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-xl font-bold text-white" style={{ background: chartPalette[(p.position + 3) % chartPalette.length] }}>{p.position}</span>
                      <div className="min-w-0 flex-1 leading-tight">
                        <div className="truncate font-semibold text-[14px]">{p.template ?? 'Wording'}</div>
                        <div className="truncate text-[12.5px] text-text3">v{p.version} · {p.approved_by ?? '—'}</div>
                      </div>
                      {p.source && <SourceChip>{p.source}</SourceChip>}
                    </div>
                  ))}
                </div>
                {d.parts.some((p) => p.test) && (
                  <Link to="/reports/tests" className="mt-3 inline-block text-[13.5px] font-semibold text-[#6d28d9] hover:underline">Open the wording for {d.parts.find((p) => p.test)?.test}</Link>
                )}
                {r.checked_by && <div className="mt-4 flex items-center gap-2 rounded-xl bg-good-bg px-3 py-2 text-[13px] text-good"><CheckCheck className="size-4" />Values confirmed by {r.checked_by} at {fmtTime(r.checked_at)}</div>}
              </Card>
            </div>
          )}

          {e && r.status === 'ready' && !approve.isSuccess && (
            <IfCan module="reports" waitingFor="a pathologist">
              <ApprovalBar who={me?.full_name ?? ''} role="Pathologist" primary="Approve and send" primaryIcon={Send} loading={approve.isPending}
                onPrimary={() => approve.mutate()} onSendBack={() => setBack(true)} />
            </IfCan>
          )}
          {e && (r.status === 'sent' || approve.isSuccess) && (
            <ApprovalBar who="" role="" primary="" onPrimary={() => {}} done={{ by: e.approved_by ?? me?.full_name ?? '', at: e.approved_at ? fmtDateTime(e.approved_at) : 'just now' }} />
          )}
          {r.status === 'on_hold' && <Card className="flex items-center gap-2 p-4 text-[14px]"><ShieldCheck className="size-5 text-critical" />A result is on hold. <Link className="font-semibold text-[#6d28d9]" to="/reports/holds">Open results on hold</Link></Card>}

          <Modal open={back} onClose={() => setBack(false)} title="Send back" footer={<Button variant="danger" loading={sendBack.isPending} onClick={() => sendBack.mutate()}>Send back to the lab</Button>}>
            <Field label="What needs to change?"><Textarea value={reason} onChange={(ev) => setReason(ev.target.value)} /></Field>
          </Modal>
        </div>
      )
    }}</Async>
  )
}

function Phone({ d }: { d: Exp }) {
  const [playing, setPlaying] = useState(false)
  const [t, setT] = useState(0)
  const total = d.explanation?.voice_seconds ?? 80
  useEffect(() => {
    if (!playing) return
    const h = setInterval(() => setT((x) => (x + 1 >= total ? (setPlaying(false), 0) : x + 1)), 1000)
    return () => clearInterval(h)
  }, [playing, total])
  const mm = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
  return (
    <div className="mx-auto w-full max-w-[420px] rounded-[34px] bg-midnight p-3 shadow-2xl">
      <div className="overflow-hidden rounded-[26px] bg-[#ECE5DD]">
        <div className="flex items-center gap-3 bg-[#075E54] px-4 py-3 text-white">
          <span className="inline-flex size-9 items-center justify-center rounded-full bg-gradient-to-br from-[#8b5cf6] to-[#ec4899] font-bold">M</span>
          <div className="leading-tight"><div className="font-semibold">Meghna Diagnostics</div><div className="text-[12px] text-white/75">WhatsApp</div></div>
        </div>
        <div className="max-h-[560px] space-y-2 overflow-y-auto p-3">
          <div className="flex items-center gap-3 rounded-2xl rounded-tl-sm bg-white p-3 shadow-sm">
            <span className="inline-flex size-10 items-center justify-center rounded-xl bg-[#FDE7F3] text-[#EC4899]"><FileText className="size-5" /></span>
            <div className="min-w-0 flex-1 leading-tight"><div className="truncate text-[13.5px] font-semibold">{d.report.patient.name.replace(/\s/g, '-')}-report.pdf</div>
              <div className="text-[12px] text-text3">{d.report.page_count} page{d.report.page_count > 1 ? 's' : ''} · original</div></div>
          </div>
          <div className="flex items-center gap-3 rounded-2xl bg-white p-3 shadow-sm">
            <button onClick={() => setPlaying(!playing)} className="inline-flex size-10 cursor-pointer items-center justify-center rounded-full bg-[#8B5CF6] text-white">
              {playing ? <Pause className="size-5" /> : <Play className="size-5" />}
            </button>
            <div className="flex flex-1 items-end gap-[3px]">
              {Array.from({ length: 34 }).map((_, i) => (
                <span key={i} className="w-[3px] rounded-full" style={{ height: 6 + ((i * 37) % 18), background: i / 34 <= t / total ? '#8B5CF6' : '#D6CCF5' }} />
              ))}
            </div>
            <span className="text-[12px] text-text3">{mm(playing ? t : total)}</span>
          </div>
          {d.parts.map((p) => (
            <div key={p.position} className="relative rounded-2xl bg-[#DCF8C6] px-3 py-2 pr-8 text-[14.5px] leading-6 shadow-sm">
              {p.text}
              <span className="absolute right-2 top-2 inline-flex size-5 items-center justify-center rounded-full text-[11px] font-bold text-white" style={{ background: chartPalette[(p.position + 3) % chartPalette.length] }}>{p.position}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
