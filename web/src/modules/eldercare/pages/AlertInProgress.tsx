import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Clock, HelpCircle, MapPin, Phone, PhoneForwarded, Siren, Speaker, Users, XCircle } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Async, Avatar, BackLink, Button, Card, Modal, Panel, StatusChip, Steps, Textarea, clsx, MetaChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDateTime, fmtTime } from '../../../lib/format'
import { Notice, alertKind, reachIcon, responseMeta, sensor, verdictMeta, voiceMeta } from '../lib'
import type { Alert } from '../types'

export function AlertInProgress() {
  const { aid } = useParams()
  const qc = useQueryClient()
  const [closing, setClosing] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const q = useQuery({ queryKey: ['eldercare', 'alert', aid], queryFn: () => api<Alert>(`/eldercare/alerts/${aid}`), refetchInterval: 15000 })
  const done = (d: Alert) => { qc.setQueryData(['eldercare', 'alert', aid], d); qc.invalidateQueries({ queryKey: ['eldercare', 'homes'] }) }
  const esc = useMutation({ mutationFn: () => post<Alert>(`/eldercare/alerts/${aid}/escalate`, {}), onSuccess: done })
  const close = useMutation({ mutationFn: (b: { outcome: string | null; note: string | null }) => post<Alert>(`/eldercare/alerts/${aid}/close`, b), onSuccess: (d) => { setClosing(null); done(d) } })
  return (
    <div className="space-y-5">
      <Async q={q}>{(a) => {
        const k = alertKind(a.kind)
        const closed = a.status === 'closed'
        const v = voiceMeta[a.voice_check] ?? voiceMeta.not_done
        const chain = ['Sensor', 'Voice check', ...a.steps.map((s) => short(s.full_name)), ...(a.next_contact ? [short(a.next_contact.full_name)] : [])]
        const current = closed ? chain.length : 2 + Math.max(0, a.steps.length - 1)
        return (
          <>
            <BackLink to={`/eldercare/homes/${a.home_id}`} label={`${a.resident}'s home`} />
            <Card className={clsx('overflow-hidden', !closed && 'border-[#fecdca]')}>
              <div className={clsx('flex flex-wrap items-center gap-4 border-b p-5', closed ? 'border-line' : 'border-[#fecdca] bg-critical-bg')}>
                <span className={clsx('inline-flex size-10 items-center justify-center rounded-lg border bg-white', closed ? 'border-line text-text2' : 'border-[#fecdca] text-critical')}><k.icon className="size-5" /></span>
                <div className="min-w-0 flex-1">
                  <div className={clsx('text-[12px] font-semibold uppercase tracking-wide', closed ? 'text-text3' : 'text-critical')}>{closed ? 'Alert closed' : 'Alert in progress'}</div>
                  <h1 className="text-[21px] leading-7">{k.label} · {a.resident}</h1>
                  <div className="flex flex-wrap items-center gap-3 text-[13.5px] text-text2"><span className="inline-flex items-center gap-1"><MapPin className="size-4" />{a.address_line}</span><span className="inline-flex items-center gap-1"><Clock className="size-4" />Raised {fmtTime(a.raised_at)}</span></div>
                </div>
                {!closed && (
                  <div className="rounded-lg border border-[#fecdca] bg-white px-4 py-2 text-center">
                    <div className="text-[26px] font-semibold leading-none tabular-nums text-critical">{a.minutes_open}</div>
                    <div className="mt-1 text-[12px] text-text3">minutes open</div>
                  </div>
                )}
                {a.resident_phone && <a href={`tel:${a.resident_phone}`}><Button variant="secondary" icon={Phone}>Call {a.resident.split(' ')[0]}</Button></a>}
              </div>
              <div className="px-5 py-4"><Steps steps={chain} current={current} color="eldercare" /></div>
            </Card>

            {closed && (
              <Card className="flex flex-wrap items-center gap-3 bg-good-bg px-5 py-4">
                <CheckCircle2 className="size-6 text-good" />
                <div className="flex-1 text-[14px]"><b>Closed by {a.closed_by}</b> <span className="text-text2">· {fmtDateTime(a.closed_at)}</span>{a.outcome_note && <div className="text-text2">{a.outcome_note}</div>}</div>
                {a.outcome && <MetaChip m={verdictMeta[a.outcome]} />}
              </Card>
            )}

            <div className="grid gap-5 lg:grid-cols-[1fr_1.4fr]">
              <div className="space-y-5">
                <Panel title="What happened" icon={Siren} color="eldercare">
                  {a.trigger ? (
                    <div className="flex items-center gap-3 rounded-lg bg-critical-bg px-3 py-3">
                      {(() => { const s = sensor(a.trigger.sensor ?? ''); return <span className="inline-flex size-10 items-center justify-center rounded-lg bg-critical-bg text-critical"><s.icon className="size-[18px]" /></span> })()}
                      <div className="text-[14px]"><div className="font-semibold">{sensor(a.trigger.sensor ?? '').label} · {a.trigger.room}</div><div className="text-text2">{fmtTime(a.trigger.occurred_at)}</div></div>
                    </div>
                  ) : <div className="text-[14px] text-text2">Raised by the routine check</div>}
                </Panel>
                <Panel title="Voice check" icon={Speaker} color="eldercare">
                  <div className="flex items-center gap-3">
                    <span className="inline-flex size-12 items-center justify-center rounded-lg bg-[#EEF4FA] text-[#3A7CC0]"><Speaker className="size-6" /></span>
                    <div className="flex-1 text-[14px] text-text2">The speaker asked “Are you all right?”</div>
                    <MetaChip m={v} />
                  </div>
                </Panel>
                {!closed && (
                  <Panel title="Close the alert" icon={CheckCircle2} color="eldercare">
                    <div className="grid grid-cols-3 gap-2">
                      {(['real', 'false', 'unknown'] as const).map((o) => {
                        const m = verdictMeta[o]
                        const Icon = o === 'real' ? Siren : o === 'false' ? XCircle : HelpCircle
                        return (
                          <button key={o} onClick={() => { setClosing(o); setNote('') }} className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-line bg-white p-3 text-center hover:border-strong-line">
                            <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: m.hex }}><Icon className="size-[18px]" /></span>
                            <span className="text-[13.5px] font-semibold">{o === 'real' ? 'It was real' : m.label}</span>
                          </button>
                        )
                      })}
                    </div>
                  </Panel>
                )}
              </div>

              <Panel title="People told, in order" icon={Users} color="eldercare"
                action={!closed && (a.next_contact
                  ? <Button icon={PhoneForwarded} loading={esc.isPending} onClick={() => esc.mutate()}>Call next: {short(a.next_contact.full_name)}</Button>
                  : <StatusChip status="watch">Final step reached</StatusChip>)}>
                <ol className="relative space-y-3">
                  {a.steps.map((s, i: number) => {
                    const r = s.response ? responseMeta[s.response] : null
                    const live = !closed && i === a.steps.length - 1 && !s.response
                    const Ch = reachIcon[s.channel] ?? Phone
                    return (
                      <li key={s.step_no} className={clsx('flex items-center gap-3 rounded-lg border-2 p-3', live ? 'border-eldercare-500 bg-[#F5F8FC]' : 'border-line')}>
                        <span className="inline-flex size-7 shrink-0 items-center justify-center rounded-full bg-midnight text-[13px] font-semibold text-white">{s.step_no}</span>
                        <Avatar name={s.full_name ?? '?'} size={38} />
                        <div className="min-w-0 flex-1">
                          <div className="font-semibold">{s.full_name} <span className="font-normal text-text3">· {s.relation}</span></div>
                          <div className="flex items-center gap-1.5 text-[13px] text-text2"><Ch className="size-3.5" />{s.channel === 'app' ? 'App alert' : s.channel === 'sms' ? 'SMS' : 'Call'} · {fmtTime(s.sent_at)}{s.responded_at ? ` → ${fmtTime(s.responded_at)}` : ''}</div>
                        </div>
                        {r ? <MetaChip m={r} /> : live ? <StatusChip status="info" icon={Clock}>Waiting</StatusChip> : null}
                      </li>
                    )
                  })}
                  {a.next_contact && !closed && (
                    <li className="flex items-center gap-3 rounded-lg border-2 border-dashed border-line p-3 opacity-80">
                      <span className="inline-flex size-7 shrink-0 items-center justify-center rounded-full bg-line text-[13px] font-semibold">{a.steps.length + 1}</span>
                      <Avatar name={a.next_contact.full_name} size={38} />
                      <div className="min-w-0 flex-1"><div className="font-semibold">{a.next_contact.full_name} <span className="font-normal text-text3">· {a.next_contact.relation}</span></div><div className="text-[13px] text-text3">Next if no answer</div></div>
                      <StatusChip status="neutral">Next</StatusChip>
                    </li>
                  )}
                  {!a.steps.length && <li className="text-[14px] text-text3">Nobody told yet</li>}
                </ol>
              </Panel>
            </div>
            <Notice text={a.notice} />
            <Modal open={!!closing} onClose={() => setClosing(null)} title={closing ? (closing === 'real' ? 'Close: it was real' : `Close: ${verdictMeta[closing].label}`) : ''}
              footer={<><Button variant="secondary" onClick={() => setClosing(null)}>Cancel</Button><Button loading={close.isPending} onClick={() => close.mutate({ outcome: closing, note: note || null })}>Close alert</Button></>}>
              <Textarea placeholder="What did you find? (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
            </Modal>
          </>
        )
      }}</Async>
    </div>
  )
}

const short = (n?: string | null) => { if (!n) return 'Contact'; const p = n.split(' '); return p[0].endsWith('.') && p[1] ? `${p[0]} ${p[1]}` : p[0] }
