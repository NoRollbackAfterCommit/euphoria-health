import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, Check, CheckCircle2, ClipboardCheck, Dna, Send, ShieldCheck, Users, X, XCircle } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { BarsChart } from '../../../components/charts'
import { Async, Avatar, BackLink, Button, Card, IconBubble, Modal, Panel, ProgressBar, SampleDataChip, SourceChip, StatusChip, Textarea, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDateTime } from '../../../lib/format'
import { shortDay, waitLabel } from '../lib'

type Reason = { key: string; label: string }

export function ClusterReview() {
  const { id } = useParams()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['infection', 'cluster', id], queryFn: () => api<any>(`/infection/clusters/${id}`) })
  const reasons = useQuery({ queryKey: ['infection', 'reasons'], queryFn: () => api<{ confirm: Reason[]; dismiss: Reason[] }>('/infection/decision-reasons') })
  const checklist = useQuery({ queryKey: ['infection', 'checklist', id], queryFn: () => api<any>(`/infection/clusters/${id}/checklist`) })
  const [mode, setMode] = useState<'confirm' | 'dismiss' | null>(null)
  const [picked, setPicked] = useState<string[]>([])
  const [note, setNote] = useState('')
  const decide = useMutation({
    mutationFn: () => post(`/infection/clusters/${id}/decision`, { decision: mode, reasons: picked, note: note || undefined }),
    onSuccess: () => { setMode(null); setPicked([]); setNote(''); qc.invalidateQueries({ queryKey: ['infection'] }) },
  })
  const msg = useQuery({ queryKey: ['infection', 'message', id], queryFn: () => api<any>(`/infection/clusters/${id}/message`), enabled: q.data?.status === 'confirmed' })
  const notify = useMutation({ mutationFn: () => post<any>(`/infection/clusters/${id}/notify`, {}) })

  return (
    <Async q={q}>{(c) => {
      const toggle = (k: string) => setPicked((p) => (p.includes(k) ? p.filter((x) => x !== k) : [...p, k]))
      const list = mode ? reasons.data?.[mode] ?? [] : []
      return (
        <div className="space-y-5">
          <BackLink to="/infection" label="ward map" />
          <Card className="relative overflow-hidden p-6" accent="infection">
            <div className="flex flex-wrap items-start gap-4">
              <IconBubble icon={Dna} color="infection" size="lg" solid />
              <div className="flex-1 min-w-[240px]">
                <div className="flex flex-wrap items-center gap-2">
                  {c.status === 'possible' && <StatusChip status="critical">Review required</StatusChip>}
                  {c.status === 'confirmed' && <StatusChip status="critical" icon={CheckCircle2}>Confirmed</StatusChip>}
                  {c.status === 'dismissed' && <StatusChip status="neutral" icon={XCircle}>Dismissed</StatusChip>}
                  {c.waiting_minutes != null && <span className="text-[13px] text-text3">Waiting {waitLabel(c.waiting_minutes)}</span>}
                  <SampleDataChip />
                </div>
                <h1 className="mt-2 text-[28px] leading-9">Possible cluster in {c.ward}</h1>
                <p className="text-text2"><b className="text-infection-700">{c.isolate_count}</b> <i>{c.organism}</i> · same pattern · {c.window_days} days</p>
              </div>
              <div className="flex gap-3">
                {[{ l: 'Patients', v: c.patients.length, i: Users }, { l: 'Days', v: c.window_days, i: CalendarDays }, { l: 'Round checks', v: checklist.data ? `${checklist.data.done_count}/${checklist.data.total}` : '—', i: ClipboardCheck }].map((s) => (
                  <div key={s.l} className="rounded-2xl bg-infection-100 px-4 py-2.5 text-center"><s.i className="mx-auto size-4 text-infection-700" /><div className="font-heading text-[24px] leading-7">{s.v}</div><div className="text-[12px] text-text3">{s.l}</div></div>
                ))}
              </div>
            </div>
            <p className="mt-3 text-[13px] text-text3">Fixed rules found this, not an AI model. It is a flag for you to check, not a diagnosis.</p>
          </Card>

          <div className="grid gap-5 lg:grid-cols-[1.25fr_1fr]">
            <Panel title="Patients" icon={Users} color="infection">
              <div className="space-y-2.5">
                {c.patients.map((p: any) => (
                  <div key={p.culture_id} className="flex items-center gap-3 rounded-2xl border border-line p-3">
                    <Avatar name={p.name} />
                    <div className="min-w-0 flex-1">
                      <div className="font-semibold">{p.name}{p.age ? `, ${p.age}` : ''}</div>
                      <div className="text-[12.5px] text-text3">Admitted {shortDay(p.admitted_at)}</div>
                    </div>
                    <span className="rounded-xl bg-mist px-2.5 py-1 text-center text-[12px]"><b className="block text-[15px]">{p.bed}</b>Bed</span>
                    <span className="rounded-xl bg-infection-100 px-2.5 py-1 text-center text-[12px] text-infection-700"><b className="block text-[15px]">{p.sample}</b>{shortDay(p.collected_at)}</span>
                    <span className="rounded-xl bg-claims-100 px-2.5 py-1 text-center text-[12px] text-claims-700"><b className="block text-[15px]">Day {p.day_of_stay}</b>of stay</span>
                    <SourceChip>{p.source}</SourceChip>
                  </div>
                ))}
              </div>
            </Panel>
            <Panel title="Shared resistance pattern" icon={Dna} color="infection">
              <div className="grid grid-cols-2 gap-2">
                {c.pattern.map((p: any) => (
                  <div key={p.antibiotic} className={clsx('flex items-center gap-2 rounded-xl px-3 py-2.5', p.result === 'R' ? 'bg-[#FFE6EA]' : p.result === 'S' ? 'bg-[#E3F9EA]' : 'bg-[#FFF4DC]')}>
                    <span className={clsx('inline-flex size-7 items-center justify-center rounded-lg font-bold text-white', p.result === 'R' ? 'bg-[#F43F5E]' : p.result === 'S' ? 'bg-[#22C55E]' : 'bg-[#F59E0B]')}>{p.result}</span>
                    <div className="min-w-0"><div className="truncate text-[13.5px] font-semibold">{p.antibiotic}</div><div className="text-[12px] text-text3">{p.result === 'R' ? 'Resistant' : p.result === 'S' ? 'Susceptible' : 'Intermediate'}{p.same ? ' · all match' : ' · mixed'}</div></div>
                  </div>
                ))}
              </div>
              <div className="mt-3"><SourceChip>Susceptibility results, {c.patients.length} reports</SourceChip></div>
            </Panel>
          </div>

          <Panel title="Isolates by day" icon={CalendarDays} color="infection">
            <div className="overflow-x-auto">
              <div className="flex min-w-[640px] gap-1.5">
                {c.timeline.map((d: any) => (
                  <div key={d.day} className={clsx('flex-1 rounded-xl p-1.5 text-center', d.in_window ? 'bg-infection-100' : 'bg-mist')}>
                    <div className="text-[11.5px] text-text3">{new Date(d.day).toLocaleDateString('en-IN', { day: 'numeric' })}</div>
                    <div className="mt-1 flex min-h-16 flex-col items-center justify-end gap-1">
                      {d.isolates.map((i: any) => (
                        <span key={i.name} title={`${i.name}, bed ${i.bed}, ${i.sample}`} className="inline-flex h-7 w-full items-center justify-center rounded-lg bg-[#F43F5E] text-[11.5px] font-bold text-white">B{i.bed}</span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
            <div className="mt-2 flex gap-4 text-[12.5px] text-text3"><span className="inline-flex items-center gap-1.5"><span className="size-3 rounded bg-[#F43F5E]" />Positive sample (bed)</span><span className="inline-flex items-center gap-1.5"><span className="size-3 rounded bg-infection-100" />Flag window</span></div>
          </Panel>

          <div className="grid gap-5 lg:grid-cols-2">
            <Panel title="Why this was flagged" icon={ShieldCheck} color="infection" bodyClass="space-y-2">
              {c.checks.map((k: any) => (
                <div key={k.key} className="flex items-start gap-3 rounded-xl border border-line p-3">
                  <span className={clsx('mt-0.5 inline-flex size-6 items-center justify-center rounded-full text-white', k.ok ? 'bg-good' : 'bg-watch')}>{k.ok ? <Check className="size-3.5" /> : <X className="size-3.5" />}</span>
                  <div className="min-w-0 flex-1"><div className="font-semibold">{k.label}</div><div className="text-[13px] text-text2">{k.detail}</div></div>
                  <SourceChip>{k.source}</SourceChip>
                </div>
              ))}
            </Panel>
            <Panel title="Against the ward's baseline" icon={CalendarDays} color="infection">
              <BarsChart data={c.weekly.map((w: any) => ({ week: shortDay(w.week), isolates: w.count }))} x="week" series={[{ key: 'isolates', label: 'Isolates', color: '#F43F5E' }]} height={220} />
              <p className="text-[12.5px] text-text3">By week, this organism on this ward. 12 weeks.</p>
            </Panel>
          </div>

          {checklist.data && checklist.data.total > 0 && (
            <Panel title="Ward round checklist" icon={ClipboardCheck} color="infection" action={<span className="text-[13px] text-text3">From the nurse's phone</span>}>
              <ProgressBar value={checklist.data.done_count} max={checklist.data.total} color="#F43F5E" className="mb-3" />
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                {checklist.data.items.map((i: any) => (
                  <div key={i.key} className={clsx('flex items-center gap-2 rounded-xl px-3 py-2 text-[13.5px]', i.done ? 'bg-good-bg text-good' : 'bg-mist text-text2')}>
                    {i.done ? <CheckCircle2 className="size-4 shrink-0" /> : <span className="size-4 shrink-0 rounded-full border-2 border-strong-line" />}{i.label}
                  </div>
                ))}
              </div>
            </Panel>
          )}

          {c.status === 'confirmed' && msg.data && (
            <Panel title="Tell the team" icon={Send} color="infection">
              <div className="flex flex-wrap gap-2 mb-3">{msg.data.recipients.map((r: any) => <span key={r.id} className="inline-flex items-center gap-2 rounded-full bg-mist py-1 pl-1 pr-3 text-[13px]"><Avatar name={r.name} size={24} />{r.name} · {r.role}</span>)}</div>
              <div className="rounded-xl bg-mist p-3 text-[14px]">{msg.data.body}</div>
              <div className="mt-3 flex items-center gap-3">
                <span className="text-[12.5px] text-text3">Fixed template · no patient names</span>
                {notify.data ? <StatusChip status="good">Sent to {notify.data.sent_to.length}</StatusChip>
                  : <Button className="ml-auto" icon={Send} loading={notify.isPending} onClick={() => notify.mutate()}>Send to both</Button>}
              </div>
            </Panel>
          )}

          {c.status === 'possible' ? (
            <Card className="sticky bottom-4 z-10 flex flex-wrap items-center gap-3 px-5 py-3.5 shadow-[0_12px_32px_-12px_rgba(14,22,51,.35)]">
              <Avatar name={c.decide_as.name} size={34} />
              <div className="flex-1 text-[14px]">You are deciding as <b>{c.decide_as.name}</b>, <span className="text-text2">{c.decide_as.role}</span></div>
              <Button variant="secondary" icon={XCircle} onClick={() => setMode('dismiss')}>Dismiss with a reason</Button>
              <Button variant="danger" icon={ShieldCheck} onClick={() => setMode('confirm')}>Confirm cluster</Button>
            </Card>
          ) : (
            <Card className={clsx('flex items-center gap-3 px-5 py-3.5', c.status === 'confirmed' ? 'bg-good-bg' : 'bg-mist')}>
              {c.status === 'confirmed' ? <CheckCircle2 className="size-6 text-good" /> : <XCircle className="size-6 text-text3" />}
              <div className="text-[14px]"><b>{c.status === 'confirmed' ? 'Confirmed' : 'Dismissed'} by {c.reviewed_by}</b> <span className="text-text2">· {fmtDateTime(c.reviewed_at)} · {c.review_reason}</span></div>
            </Card>
          )}

          <Modal open={!!mode} onClose={() => setMode(null)} title={mode === 'confirm' ? 'Confirm cluster' : 'Dismiss this flag'}
            footer={<><Button variant="secondary" onClick={() => setMode(null)}>Cancel</Button>
              <Button variant={mode === 'confirm' ? 'danger' : 'primary'} disabled={!picked.length} loading={decide.isPending} onClick={() => decide.mutate()}>{mode === 'confirm' ? 'Confirm and tell the team' : 'Dismiss this flag'}</Button></>}>
            <div className="space-y-2">
              {list.map((r) => (
                <button key={r.key} onClick={() => toggle(r.key)} className={clsx('flex w-full items-center gap-3 rounded-xl border-2 px-3 py-2.5 text-left cursor-pointer', picked.includes(r.key) ? 'border-infection-500 bg-infection-100' : 'border-line')}>
                  <span className={clsx('inline-flex size-5 items-center justify-center rounded-md', picked.includes(r.key) ? 'bg-infection-500 text-white' : 'border-2 border-strong-line')}>{picked.includes(r.key) && <Check className="size-3.5" />}</span>{r.label}
                </button>
              ))}
              <Textarea placeholder="Note for the microbiologist (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
              <p className="text-[13px] text-text3">At least one reason is needed.{mode === 'confirm' && ' Confirming sends this to the microbiologist and the committee.'}</p>
              {decide.error && <p className="text-critical text-[13px]">{(decide.error as Error).message}</p>}
            </div>
          </Modal>
        </div>
      )
    }}</Async>
  )
}
