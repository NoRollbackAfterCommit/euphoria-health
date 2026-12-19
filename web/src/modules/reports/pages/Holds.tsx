import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, Clock, FlaskConical, History, MessageSquareText, Phone, PhoneCall, Repeat, ShieldCheck, Stethoscope, Volume2 } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { BandTrend } from '../../../components/charts'
import {
  ApprovalBar, Async, Avatar, Button, Card, EmptyState, Field, Modal, PageTitle, SourceChip, StatusChip, Tabs, Textarea, clsx,
} from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { fmtTime } from '../../../lib/format'
import { Fact, shortDate, who } from '../lib'

type Hold = {
  id: string; report_id: string; status: string; test: string; value: string; unit: string; flag: string; flag_word: string
  held_at: string; held_minutes: number; released_at: string | null; released_by: string | null; panel: string
  patient: { id: string; name: string; age: number; sex: string }
}
type HoldDetail = Hold & {
  range_text: string; range_low: number | null; range_high: number | null; critical_limit: string | null
  history: { date: string; value: number; current: boolean }[]; previous: { date: string; value: number } | null
  repeat_value: string | null; sample_note: string; referring_doctor: string; source: string
  calls: { at: string; by: string; note: string }[]; note: string | null
}

export function Holds() {
  const [tab, setTab] = useState<'held' | 'released'>('held')
  const [params, setParams] = useSearchParams()
  const held = useQuery({ queryKey: ['reports', 'holds', 'held'], queryFn: () => api<Hold[]>('/reports/holds/list?state=held') })
  const released = useQuery({ queryKey: ['reports', 'holds', 'released'], queryFn: () => api<Hold[]>('/reports/holds/list?state=released') })
  const list = tab === 'held' ? held : released
  const selected = params.get('id') ?? list.data?.[0]?.id

  return (
    <div className="space-y-5">
      <PageTitle title={held.data?.length ? `${held.data.length} critical results wait for you` : 'Results on hold'}
        subtitle="Nothing reaches the patient until a pathologist releases it" />
      <div className="grid gap-5 lg:grid-cols-[340px_minmax(0,1fr)]">
        <div className="space-y-3">
          <Tabs color="reports" value={tab} onChange={(v) => { setTab(v); setParams({}) }} items={[
            { value: 'held', label: 'On hold', icon: AlertTriangle, count: held.data?.length },
            { value: 'released', label: 'Released today', icon: CheckCircle2, count: released.data?.length }]} />
          <Async q={list}>{(rows) => rows.length === 0 ? <Card><EmptyState icon={ShieldCheck} color="reports" title="Nothing on hold" /></Card> : (
            <div className="space-y-2">
              {rows.map((h) => (
                <button key={h.id} onClick={() => setParams({ id: h.id })}
                  className={clsx('flex w-full cursor-pointer items-center gap-3 rounded-2xl border bg-white p-3 text-left transition',
                    selected === h.id ? 'border-[#F43F5E] ring-2 ring-[#F43F5E]/15' : 'border-line hover:border-strong-line')}>
                  <span className={clsx('inline-flex size-12 shrink-0 flex-col items-center justify-center rounded-2xl text-white leading-none',
                    h.status === 'held' ? 'bg-gradient-to-br from-[#e11d48] to-[#fb923c]' : 'bg-gradient-to-br from-[#16a34a] to-[#22c55e]')}>
                    <b className="text-[15px]">{h.value}</b><span className="text-[10px] opacity-90">{h.unit}</span>
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-semibold">{h.test}</div>
                    <div className="truncate text-[13px] text-text3">{h.patient.name}, {who(h.patient)}</div>
                  </div>
                  {h.status === 'held' ? <StatusChip status="critical" icon={Clock}>{h.held_minutes} min</StatusChip>
                    : <StatusChip status="good">{fmtTime(h.released_at)}</StatusChip>}
                </button>
              ))}
            </div>
          )}</Async>
        </div>
        {selected ? <Detail id={selected} onDone={() => setParams({})} /> : <Card><EmptyState icon={ShieldCheck} color="reports" title="Pick a result" /></Card>}
      </div>
    </div>
  )
}

function Detail({ id, onDone }: { id: string; onDone: () => void }) {
  const { me, hasRole } = useAuth()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['reports', 'hold', id], queryFn: () => api<HoldDetail>(`/reports/holds/${id}`) })
  const [call, setCall] = useState(false)
  const [preview, setPreview] = useState(false)
  const [back, setBack] = useState(false)
  const [text, setText] = useState('')
  const refresh = () => qc.invalidateQueries({ queryKey: ['reports'] })
  const release = useMutation({ mutationFn: () => post(`/reports/holds/${id}/release`, { note: text || null }), onSuccess: () => { refresh(); onDone() } })
  const sendBack = useMutation({ mutationFn: () => post(`/reports/holds/${id}/send-back`, { reason: text || 'Repeat the test' }), onSuccess: () => { setBack(false); refresh(); onDone() } })
  const rec = useMutation({ mutationFn: () => post(`/reports/holds/${id}/call`, { note: text || `Told ${q.data?.referring_doctor}` }), onSuccess: () => { setCall(false); setText(''); refresh() } })

  return (
    <Async q={q}>{(h) => {
      const up = h.flag === 'critical_high'
      const data = h.history.map((p) => ({ when: p.current ? 'Today' : shortDate(p.date), value: p.value }))
      const band: [number, number] | undefined = h.range_low != null && h.range_high != null ? [h.range_low, h.range_high] : undefined
      return (
        <div className="space-y-4">
          <div className="relative overflow-hidden rounded-[20px] bg-gradient-to-br from-[#e11d48] via-[#f43f5e] to-[#fb923c] p-5 text-white">
            <AlertTriangle className="pointer-events-none absolute -right-4 -bottom-6 size-36 text-white/15" />
            <div className="flex flex-wrap items-center gap-4">
              <Avatar name={h.patient.name} size={46} />
              <div className="flex-1">
                <div className="text-[13px] text-white/85">{h.patient.name}, {who(h.patient)} · {h.panel}</div>
                <div className="font-heading text-[22px]">{h.test} is {up ? 'above' : 'below'} the critical limit</div>
              </div>
              <div className="rounded-2xl bg-white/20 px-4 py-2 text-center backdrop-blur">
                <div className="font-heading text-[34px] leading-9">{h.value}</div><div className="text-[12px]">{h.unit}</div>
              </div>
            </div>
            <div className="mt-3 flex flex-wrap gap-2 text-[13px]">
              <span className="rounded-full bg-white/20 px-3 py-1">{h.status === 'held' ? <>Held {h.held_minutes} min · since {fmtTime(h.held_at)}</> : <>Released by {h.released_by} at {fmtTime(h.released_at)}</>}</span>
              <span className="rounded-full bg-white/20 px-3 py-1">Range {h.range_text} {h.unit}</span>
              {h.critical_limit && <span className="rounded-full bg-white/20 px-3 py-1">Critical {up ? 'above' : 'below'} {h.critical_limit}</span>}
            </div>
          </div>

          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_280px]">
            <Card className="p-4">
              <div className="mb-2 flex items-center gap-2"><History className="size-4 text-[#8B5CF6]" /><b>Earlier values</b>
                <span className="ml-auto"><SourceChip>{h.source}</SourceChip></span></div>
              <BandTrend data={data} name={h.test} color="#F43F5E" band={band} height={210} />
              <div className="mt-1 text-[12.5px] text-text3"><span className="mr-1 inline-block size-2.5 rounded-sm bg-[#BBF7D0]" />Range on the report</div>
            </Card>
            <div className="space-y-2">
              <Fact icon={History} label="Last report" value={h.previous ? `${h.previous.value} ${h.unit} · ${shortDate(h.previous.date)}` : '—'} color="#8B5CF6" />
              <Fact icon={Repeat} label="Repeat run, same sample" value={h.repeat_value ?? 'Not run'} color="#F59E0B" />
              <Fact icon={FlaskConical} label="Sample note" value={h.sample_note} color="#14B8A6" />
              <Fact icon={Stethoscope} label="Referring doctor" value={h.referring_doctor} color="#0EA5E9" />
              <Fact icon={MessageSquareText} label="Message to patient" value="Bengali + voice note" color="#EC4899" />
            </div>
          </div>

          {h.calls.length > 0 && (
            <Card className="space-y-1.5 p-4">
              {h.calls.map((c, i) => <div key={i} className="flex items-center gap-2 text-[13.5px]"><PhoneCall className="size-4 text-good" /><b>{c.note}</b><span className="text-text3">· {c.by}, {fmtTime(c.at)}</span></div>)}
            </Card>
          )}

          {h.status === 'held' && (
            <>
              <div className="flex flex-wrap justify-end gap-2">
                <Button variant="secondary" icon={Phone} onClick={() => { setText(''); setCall(true) }}>Record a call</Button>
                <Button variant="secondary" icon={MessageSquareText} onClick={() => setPreview(true)}>Preview message</Button>
              </div>
              {hasRole('pathologist') ? (
                <ApprovalBar who={me?.full_name ?? ''} role="Pathologist" primary="Release result" loading={release.isPending}
                  onPrimary={() => release.mutate()} onSendBack={() => { setText(''); setBack(true) }} />
              ) : <Card className="p-4 text-[14px] text-text2">Only a pathologist can release this result.</Card>}
            </>
          )}

          <Modal open={call} onClose={() => setCall(false)} title="Record a call" footer={<Button icon={PhoneCall} loading={rec.isPending} onClick={() => rec.mutate()}>Save call</Button>}>
            <Field label={`Who did you tell? (${h.referring_doctor})`}><Textarea value={text} onChange={(e) => setText(e.target.value)} placeholder={`Told ${h.referring_doctor} by phone`} /></Field>
          </Modal>
          <Modal open={back} onClose={() => setBack(false)} title="Send back for a repeat" footer={<Button variant="danger" loading={sendBack.isPending} onClick={() => sendBack.mutate()}>Send back</Button>}>
            <Field label="Reason"><Textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="Repeat on a fresh sample" /></Field>
          </Modal>
          <Modal open={preview} onClose={() => setPreview(false)} title="Message after release">
            <div className="rounded-2xl bg-[#E7FBE9] p-4 text-[14.5px] leading-6">
              নমস্কার {h.patient.name}। আপনার {h.test} {h.value} {h.unit}। একজন প্যাথোলজিস্ট এই মান দেখে ছেড়েছেন। আজই আপনার ডাক্তারের সঙ্গে কথা বলুন।
            </div>
            <div className="mt-3 flex items-center gap-2 text-[13px] text-text2"><Volume2 className="size-4 text-[#8B5CF6]" />Voice note in Bengali is made on this server</div>
          </Modal>
        </div>
      )
    }}</Async>
  )
}
