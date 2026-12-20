import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CameraOff, FileCheck2, Headphones, Languages, Mic, PauseCircle, Phone, ShieldOff, Smartphone, Speaker, UserCheck, Wrench, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Async, Avatar, Button, Modal, Panel, StatusChip, Textarea, MetaChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDate, fmtDateTime } from '../../../lib/format'
import { HomeHeader } from '../lib'
import type { Consent as ConsentData } from '../types'

const HOW_ICON = [Speaker, Phone, Wrench]
const PAUSE_STATE: Record<string, { label: string; status: 'info' | 'neutral' | 'watch' }> = {
  active: { label: 'Paused now', status: 'info' }, ended_on_time: { label: 'Ended on time', status: 'neutral' }, ended_early: { label: 'Ended early', status: 'watch' },
}
const BY: Record<string, string> = { patient: 'The resident', guardian: 'Guardian', family: 'Family', resident: 'Resident', care_desk: 'Care desk', family_member: 'Family' }

export function Consent() {
  const { hid } = useParams()
  const qc = useQueryClient()
  const key = ['eldercare', 'consent', hid]
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const q = useQuery({ queryKey: key, queryFn: () => api<ConsentData>(`/eldercare/homes/${hid}/consent`) })
  const wd = useMutation({ mutationFn: () => post<ConsentData>(`/eldercare/homes/${hid}/consent/withdraw`, { reason }), onSuccess: (d) => { qc.setQueryData(key, d); setOpen(false); qc.invalidateQueries({ queryKey: ['eldercare', 'homes'] }) } })
  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => {
        const c = d.current
        return (
          <>
            <HomeHeader home={d.home} />
            <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
              <Panel title="Consent in place" icon={FileCheck2} color="eldercare" action={c ? <StatusChip status="good">Given</StatusChip> : <StatusChip status="critical">Withdrawn</StatusChip>}>
                {c ? (
                  <div className="space-y-4">
                    <div className="flex flex-wrap gap-2">
                      <Pill icon={UserCheck} label={BY[c.given_by] ?? c.given_by} />
                      <Pill icon={c.method === 'spoken' ? Mic : FileCheck2} label={c.method === 'spoken' ? 'Spoken' : c.method} />
                      <Pill icon={Languages} label={c.language === 'bn' ? 'Bengali' : c.language === 'hi' ? 'Hindi' : 'English'} />
                      <Pill icon={CameraOff} label="No cameras" />
                    </div>
                    {c.wording_shown && <blockquote lang={c.language ?? undefined} className="rounded-lg border-l-4 border-eldercare-500 bg-[#F5F8FC] px-4 py-3 text-[15px] leading-7">“{c.wording_shown}”</blockquote>}
                    <div className="text-[13px] text-text3">Recorded by {c.recorded_by ?? '—'} · {fmtDateTime(c.given_at)}</div>
                    <Button variant="danger" icon={ShieldOff} onClick={() => { setReason(''); setOpen(true) }}>Record withdrawal</Button>
                  </div>
                ) : <p className="text-[14px] text-text2">Monitoring is paused until new consent is recorded.</p>}
              </Panel>
              <div className="space-y-5">
                <Panel title="They can stop any time by" icon={ShieldOff} color="eldercare">
                  <div className="space-y-2">
                    {d.withdraw_how.map((w: string, i: number) => { const I = HOW_ICON[i] ?? Phone; return <div key={w} className="flex items-center gap-3 rounded-lg bg-mist px-3 py-2.5 text-[14px]"><span className="inline-flex size-9 items-center justify-center rounded-lg bg-[#3A7CC0] text-white"><I className="size-4.5" /></span>{w}</div> })}
                  </div>
                </Panel>
                <Panel title="Family who can see this home" icon={Smartphone} color="eldercare">
                  {d.family.length ? d.family.map((f) => (
                    <div key={f.full_name} className="flex items-center gap-3 py-1.5"><Avatar name={f.full_name} size={34} /><div className="flex-1 text-[14px] font-medium">{f.full_name}</div><span className="text-[12.5px] text-text3">since {fmtDate(f.linked_at)}</span></div>
                  )) : <div className="text-[14px] text-text3">Nobody linked yet</div>}
                </Panel>
              </div>
            </div>
            <Panel title="Pauses" icon={PauseCircle} color="eldercare">
              {d.pauses.length ? (
                <div className="space-y-2">
                  {d.pauses.map((p) => {
                    const s = PAUSE_STATE[p.state] ?? PAUSE_STATE.ended_on_time
                    const hrs = p.ends_at ? Math.round((new Date(p.ends_at).getTime() - new Date(p.started_at).getTime()) / 36e5 * 10) / 10 : null
                    return (
                      <div key={p.id} className="flex flex-wrap items-center gap-3 rounded-lg border border-line px-3 py-2.5">
                        <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: p.state === 'active' ? '#7A5AC8' : '#A5B4FC' }}><PauseCircle className="size-[18px]" /></span>
                        <div className="min-w-[200px] flex-1"><div className="font-medium">{p.reason ?? 'Paused'}</div><div className="text-[13px] text-text3">{fmtDateTime(p.started_at)}{hrs != null ? ` · ${hrs} h` : ''} · by {BY[p.paused_by] ?? p.paused_by}</div></div>
                        <MetaChip m={s} />
                      </div>
                    )
                  })}
                </div>
              ) : <div className="flex items-center gap-2 text-[14px] text-text3"><Headphones className="size-4" />Never paused</div>}
            </Panel>
            {d.consents.length > 1 && (
              <Panel title="Consent history" icon={FileCheck2} color="eldercare">
                {d.consents.map((x) => (
                  <div key={x.id} className="flex items-center gap-3 border-t border-line py-2 text-[14px] first:border-0">
                    <span className="flex-1">{BY[x.given_by] ?? x.given_by} · {x.method}</span>
                    <span className="text-text3">{fmtDate(x.given_at)}</span>
                    {x.withdrawn_at ? <StatusChip status="neutral">Withdrawn</StatusChip> : <StatusChip status="good">Given</StatusChip>}
                  </div>
                ))}
              </Panel>
            )}
            <Modal open={open} onClose={() => setOpen(false)} title="Record withdrawal of consent"
              footer={<><Button variant="secondary" onClick={() => setOpen(false)}>Cancel</Button><Button variant="danger" disabled={!reason.trim()} loading={wd.isPending} onClick={() => wd.mutate()}>Withdraw and pause</Button></>}>
              <p className="mb-3 text-[14px] text-text2">Monitoring stops straight away. Medicine reminders stop too.</p>
              <Textarea placeholder="How did they say it?" value={reason} onChange={(e) => setReason(e.target.value)} />
            </Modal>
          </>
        )
      }}</Async>
    </div>
  )
}

function Pill({ icon: Icon, label }: { icon: LucideIcon; label: string }) {
  return <span className="inline-flex items-center gap-1.5 rounded-md bg-[#EEF4FA] px-2 py-1.5 text-[13px] font-semibold text-[#285E96]"><Icon className="size-4" />{label}</span>
}
