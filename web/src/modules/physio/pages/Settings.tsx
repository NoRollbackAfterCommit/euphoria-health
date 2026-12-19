import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, CheckCircle2, Languages, Plus, Save, ShieldCheck, SlidersHorizontal, Smartphone, Users } from 'lucide-react'
import { useState } from 'react'
import { Async, Avatar, Button, Card, Field, Input, PageTitle, Panel, SampleDataChip, Select, StatusChip, Textarea, Toggle } from '../../../components/ui'
import { useResetOn } from '../../../lib/hooks'
import { api, put } from '../../../lib/api'
import type { ClinicSettings, Language } from '../types'

type SettingsForm = { languages: Language[]; default_reminder_time: string; on_phone_statement: string }

const LANGS = [['bn', 'বাংলা', 'Bengali'], ['en', 'English', 'English'], ['hi', 'हिंदी', 'Hindi']] as const

export function Settings() {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['physio', 'settings'], queryFn: () => api<ClinicSettings>('/physio/settings') })
  const [f, setF] = useState<SettingsForm | null>(null)
  useResetOn([q.data], () => { if (q.data) setF({ languages: q.data.languages, default_reminder_time: (q.data.default_reminder_time ?? '08:30').slice(0, 5), on_phone_statement: q.data.on_phone_statement ?? '' }) })
  const save = useMutation({ mutationFn: () => put('/physio/settings', f), onSuccess: () => qc.invalidateQueries({ queryKey: ['physio', 'settings'] }) })
  const dirty = f && q.data && JSON.stringify(f) !== JSON.stringify({ languages: q.data.languages, default_reminder_time: (q.data.default_reminder_time ?? '08:30').slice(0, 5), on_phone_statement: q.data.on_phone_statement ?? '' })
  return (
    <Async q={q}>{(d) => !f ? null : (
      <div className="space-y-5">
        <PageTitle title="Clinic settings" actions={<><SampleDataChip />{dirty ? <StatusChip status="watch">Unsaved changes</StatusChip> : <StatusChip status="good" icon={CheckCircle2}>Saved</StatusChip>}
          <Button className="bg-physio-500 hover:bg-physio-700 shadow-none" icon={Save} disabled={!dirty} loading={save.isPending} onClick={() => save.mutate()}>Save settings</Button></>} />
        <div className="grid gap-5 lg:grid-cols-2">
          <Panel title="Staff" icon={Users} color="physio" action={<Button size="sm" variant="secondary" icon={Plus}>Add</Button>} bodyClass="space-y-2">
            {d.staff.map((s) => (
              <div key={s.id} className="flex items-center gap-3 rounded-xl border border-line px-3 py-2"><Avatar name={s.full_name} /><div className="flex-1"><div className="font-semibold">{s.full_name}</div><div className="text-[12.5px] text-text3">{s.phone}</div></div>
                {s.roles.map((r: string) => <StatusChip key={r} status={r === 'physiotherapist' ? 'good' : 'info'}>{r === 'physiotherapist' ? 'Sees all patients' : 'Settings only'}</StatusChip>)}</div>
            ))}
            <Field label="New tasks go to"><Select defaultValue="treating"><option value="treating">{d.new_tasks_to}</option><option value="lead">Physiotherapist in charge</option></Select></Field>
          </Panel>
          <Panel title="Reminders" icon={Bell} color="physio" bodyClass="grid gap-3 sm:grid-cols-2">
            <Field label="Default reminder"><Input type="time" value={f.default_reminder_time} onChange={(e) => setF({ ...f, default_reminder_time: e.target.value })} /></Field>
            <Field label="Weekly review day"><Select defaultValue={d.review_day}>{['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'].map((x) => <option key={x}>{x}</option>)}</Select></Field>
            <Field label="Quiet from"><Input type="time" defaultValue={d.quiet_hours.from} /></Field>
            <Field label="Quiet until"><Input type="time" defaultValue={d.quiet_hours.to} /></Field>
          </Panel>
          <Panel title="Languages" icon={Languages} color="physio" bodyClass="grid gap-2 sm:grid-cols-3">
            {LANGS.map(([k, n, e]) => (
              <div key={k} className="rounded-2xl border border-line p-3 text-center"><div className="font-heading text-[22px]">{n}</div><div className="mb-2 text-[12.5px] text-text3">{e}</div>
                <Toggle checked={f.languages.includes(k)} onChange={(v) => setF({ ...f, languages: v ? [...f.languages, k] : f.languages.filter((x) => x !== k) })} label={f.languages.includes(k) ? 'On' : 'Off'} /></div>
            ))}
            {f.languages.length === 0 && <p className="text-critical text-[13px] sm:col-span-3">Keep at least one language.</p>}
          </Panel>
          <Panel title="Default task limits" icon={SlidersHorizontal} color="physio" bodyClass="space-y-2">
            {d.limits.map((l) => <div key={l.key} className="flex items-center gap-3 rounded-xl bg-mist px-3 py-2"><span className="flex-1">{l.label}</span><Input className="w-28 text-center font-heading" defaultValue={l.value} /><span className="w-12 text-[13px] text-text3">{l.unit}</span></div>)}
          </Panel>
        </div>
        <Card className="overflow-hidden">
          <div className="flex flex-wrap items-center gap-4 bg-gradient-to-r from-[#16a34a] to-[#14b8a6] p-5 text-white">
            <span className="inline-flex size-12 items-center justify-center rounded-2xl bg-white/20"><Smartphone className="size-6" /></span>
            <div className="flex-1"><div className="font-heading text-[20px]">What stays on the phone</div><div className="text-white/85 text-[14px]">Shown to every patient before the first session</div></div>
            <ShieldCheck className="size-10 text-white/60" />
          </div>
          <div className="grid gap-4 p-5 md:grid-cols-[1fr_1fr]">
            <div className="grid grid-cols-2 gap-2 text-[13.5px]">
              {[['Camera video', 'Stays on the phone', false], ['Body outline', 'Stays on the phone', false], ['Angles and counts', 'Sent to the clinic', true], ['Pain score', 'Sent to the clinic', true]].map(([a, b, sent]) => (
                <div key={a as string} className="rounded-xl p-3" style={{ background: sent ? '#E0F4FE' : '#E3F9EA' }}><div className="font-semibold">{a as string}</div><div className="text-[12.5px]" style={{ color: sent ? '#0369a1' : '#15803d' }}>{b as string}</div></div>
              ))}
            </div>
            <Field label="Statement"><Textarea value={f.on_phone_statement} onChange={(e) => setF({ ...f, on_phone_statement: e.target.value })} /></Field>
          </div>
        </Card>
      </div>
    )}</Async>
  )
}
