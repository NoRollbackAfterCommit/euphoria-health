import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Clock, History, MessageCircle, Minus, Phone, PhoneOff, Plug, Plus, RotateCcw, Save, ShieldCheck, Siren, StopCircle, WifiOff, ClipboardList } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Async, Button, Card, Field, Input, PageTitle, Panel, StatusChip, Tabs, Textarea, clsx } from '../../../components/ui'
import { api, post, put } from '../../../lib/api'
import { Choice } from '../lib'
import { fmtDateTime } from '../../../lib/format'

type S = {
  days: string[]; start: string; end: string; retry_wait_min: number; after_last_try: string; emergency_number: string; max_retries: number
  caller_number: string; consent_wording: Record<string, string>; waiting_calls: number
  line: { name: string; connected: boolean; error: string | null; steps: string[] }
  history: { occurred_at: string; by_name: string; after: Record<string, string> }[]
}
const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']

export function Settings() {
  const q = useQuery({ queryKey: ['aftercare', 'settings'], queryFn: () => api<S>('/aftercare/settings') })
  return (
    <div className="space-y-5">
      <PageTitle title="Calling settings" subtitle="Hours, retries, fallback and consent wording" />
      <Async q={q}>{(d) => <Form key={JSON.stringify(d.history[0] ?? '')} d={d} />}</Async>
    </div>
  )
}

function Form({ d }: { d: S }) {
  const qc = useQueryClient()
  const init = useMemo(() => ({ days: d.days, start: d.start, end: d.end, retry_wait_min: d.retry_wait_min, max_retries: d.max_retries,
    after_last_try: d.after_last_try, caller_number: d.caller_number, emergency_number: d.emergency_number, consent_wording: d.consent_wording }), [d])
  const [f, setF] = useState(init)
  const [lang, setLang] = useState<'bn' | 'en' | 'hi'>('bn')
  const dirty = JSON.stringify(f) !== JSON.stringify(init)
  const test = useMutation({ mutationFn: () => post<{ ok: boolean; error?: string }>('/aftercare/settings/test-line') })
  const save = useMutation({ mutationFn: () => put('/aftercare/settings', f), onSuccess: () => qc.invalidateQueries({ queryKey: ['aftercare', 'settings'] }) })
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF({ ...f, [k]: v })
  const bad = f.start >= f.end

  return (
    <>
      {!d.line.connected && (
        <Card className="overflow-hidden border-critical/40">
          <div className="flex flex-wrap items-center gap-3 bg-critical-bg px-5 py-4">
            <span className="inline-flex size-9 items-center justify-center rounded-lg bg-critical-bg text-critical"><WifiOff className="size-[18px]" /></span>
            <div className="flex-1 min-w-[220px]"><div className="text-[15px] font-semibold text-critical">Telephone line not connected</div><div className="text-[13.5px] text-text2">{d.line.error}</div></div>
            <StatusChip status="watch" icon={Clock}>{d.waiting_calls} calls waiting</StatusChip>
            <Button icon={Plug} variant="danger" loading={test.isPending} onClick={() => test.mutate()}>Test the line</Button>
          </div>
          <ol className="grid gap-2 p-4 md:grid-cols-4">
            {d.line.steps.map((s, i) => (
              <li key={s} className="flex gap-2 rounded-lg bg-mist p-3 text-[13px]"><span className="inline-flex size-6 shrink-0 items-center justify-center rounded-full bg-critical text-[12px] font-semibold text-white">{i + 1}</span>{s}</li>
            ))}
          </ol>
          {test.data && !test.data.ok && <div className="px-5 pb-4 text-[13px] text-critical">Still not answering: {test.data.error}</div>}
        </Card>
      )}

      <div className="grid gap-5 xl:grid-cols-2">
        <Panel title="Calling hours" color="aftercare" icon={Clock}>
          <div className="flex flex-wrap gap-1.5">
            {DAYS.map((x) => {
              const on = f.days.includes(x)
              return <button key={x} type="button" onClick={() => set('days', on ? f.days.filter((y) => y !== x) : [...f.days, x])}
                className={clsx('size-11 cursor-pointer rounded-lg text-[13px] font-semibold capitalize', on ? 'border-[#b8c3fb] bg-cobalt-tint text-cobalt-text' : 'bg-mist text-text3')}>{x.slice(0, 2)}</button>
            })}
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3">
            <Field label="From"><Input type="time" value={f.start} onChange={(e) => set('start', e.target.value)} /></Field>
            <Field label="Until" error={bad ? 'Must be after the start' : undefined}><Input type="time" value={f.end} onChange={(e) => set('end', e.target.value)} /></Field>
          </div>
        </Panel>

        <Panel title="Retries" color="aftercare" icon={RotateCcw}>
          <div className="flex flex-wrap items-center gap-6">
            <Stepper label="Tries after the first" value={f.max_retries} min={0} max={5} onChange={(v) => set('max_retries', v)} />
            <Stepper label="Minutes between" value={f.retry_wait_min} min={15} max={240} step={15} onChange={(v) => set('retry_wait_min', v)} />
          </div>
          <div className="mt-4 mb-2 text-[13px] font-semibold text-text2">After the last try</div>
          <div className="grid grid-cols-3 gap-2">
            <Choice on={f.after_last_try === 'whatsapp'} onClick={() => set('after_last_try', 'whatsapp')} icon={MessageCircle} label="WhatsApp link" hex="#10B981" />
            <Choice on={f.after_last_try === 'task'} onClick={() => set('after_last_try', 'task')} icon={ClipboardList} label="Task for a person" hex="#3A7CC0" />
            <Choice on={f.after_last_try === 'stop'} onClick={() => set('after_last_try', 'stop')} icon={StopCircle} label="Stop" hex="#94A3B8" />
          </div>
        </Panel>

        <Panel title="Numbers" color="aftercare" icon={Phone}>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Caller number" error={!d.line.connected ? 'Line not connected' : undefined}><Input value={f.caller_number} onChange={(e) => set('caller_number', e.target.value)} className={clsx(!d.line.connected && 'border-critical')} /></Field>
            <Field label="Emergency number"><div className="relative"><Siren className="absolute left-3 top-3 size-4 text-critical" /><Input value={f.emergency_number} onChange={(e) => set('emergency_number', e.target.value)} className="pl-9" /></div></Field>
          </div>
        </Panel>

        <Panel title="Consent wording" color="aftercare" icon={ShieldCheck}
          action={<StatusChip status="good" icon={ShieldCheck}>Signed off · {d.consent_wording.signed_off_by}</StatusChip>}>
          <Tabs color="aftercare" value={lang} onChange={setLang} items={[{ value: 'bn', label: 'বাংলা' }, { value: 'en', label: 'English' }, { value: 'hi', label: 'हिंदी' }]} />
          <Textarea className="mt-3 min-h-24 text-[15px]" value={f.consent_wording[lang] ?? ''}
            onChange={(e) => set('consent_wording', { ...f.consent_wording, [lang]: e.target.value })} />
        </Panel>
      </div>

      <Panel title="Change history" color="aftercare" icon={History}>
        <ul className="space-y-2">
          {d.history.map((h, i) => (
            <li key={i} className="flex flex-wrap items-center gap-2 text-[13.5px]">
              <span className="size-2 rounded-full bg-[#B5527A]" /><b>{h.by_name}</b><span className="text-text3">{fmtDateTime(h.occurred_at)}</span>
              <span className="text-text2">{Object.entries(h.after ?? {}).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${typeof v === 'string' ? v : JSON.stringify(v)}`).join(' · ')}</span>
            </li>
          ))}
        </ul>
      </Panel>

      <Card className="sticky bottom-4 z-10 flex items-center gap-3 px-5 py-3.5 shadow-[0_12px_32px_-12px_rgba(14,22,51,.35)]">
        {dirty ? <StatusChip status="watch">Unsaved changes</StatusChip> : <StatusChip status="neutral" icon={PhoneOff}>No unsaved changes</StatusChip>}
        <div className="flex-1" />
        {dirty && <Button variant="secondary" onClick={() => setF(init)}>Discard</Button>}
        <Button icon={Save} disabled={!dirty || bad} loading={save.isPending} onClick={() => save.mutate()} className="!bg-[#B5527A]">Save settings</Button>
      </Card>
      {save.error && <div className="text-[13px] text-critical">{save.error.message}</div>}
    </>
  )
}

function Stepper({ label, value, onChange, min, max, step = 1 }: { label: string; value: number; onChange: (v: number) => void; min: number; max: number; step?: number }) {
  return (
    <div>
      <div className="mb-1.5 text-[13px] font-semibold text-text2">{label}</div>
      <div className="flex items-center gap-2">
        <button type="button" onClick={() => onChange(Math.max(min, value - step))} className="inline-flex size-10 cursor-pointer items-center justify-center rounded-lg bg-mist hover:bg-line"><Minus className="size-4" /></button>
        <span className="w-14 text-center text-[19px] font-semibold leading-7">{value}</span>
        <button type="button" onClick={() => onChange(Math.min(max, value + step))} className="inline-flex size-10 cursor-pointer items-center justify-center rounded-lg bg-[#FAF0F4] text-[#B5527A] hover:bg-[#F2D5E1]"><Plus className="size-4" /></button>
      </div>
    </div>
  )
}
