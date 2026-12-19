import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, BellRing, Building2, FolderOpen, Languages, Lock, Mail, Mic, PauseCircle, Save, Server, Undo2 } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Async, Button, Card, Field, IconBubble, Input, PageTitle, ProgressRing, Select, StatusChip, Toggle } from '../../../components/ui'
import { useResetOn } from '../../../lib/hooks'
import { api, put } from '../../../lib/api'
import { LANG_LABEL } from '../../../lib/format'
import { LANG_NAME, type Intake } from '../lib'

type Hold = { critical: boolean; sharp_change: boolean; unsure: boolean; release_by: string; escalate_minutes: number; escalate_to: string }
type S = {
  sender_name: string; intake_methods: string[]; languages: string[]
  branding: { lab_name: string; phone: string; registration_no: string; default_language: string; voice_note: boolean; watched_folder: string; email: string; hold_rules: Hold }
  tests_total: number; wording_coverage: Record<string, number>; intake: Intake[]
}

export function Settings() {
  const q = useQuery({ queryKey: ['reports', 'settings'], queryFn: () => api<S>('/reports/settings/lab') })
  return <Async q={q}>{(s) => <Form s={s} />}</Async>
}

function Form({ s }: { s: S }) {
  const qc = useQueryClient()
  const [v, setV] = useState(s)
  useResetOn([s], () => setV(s))
  const dirty = JSON.stringify(v) !== JSON.stringify(s)
  const save = useMutation({ mutationFn: () => put<S>('/reports/settings/lab', { sender_name: v.sender_name, intake_methods: v.intake_methods, languages: v.languages, branding: v.branding }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['reports'] }) })
  const b = v.branding
  const hr = b.hold_rules
  const setB = (x: Partial<S['branding']>) => setV({ ...v, branding: { ...b, ...x } })
  const setH = (x: Partial<Hold>) => setB({ hold_rules: { ...hr, ...x } })
  const toggle = (list: string[], k: string, on: boolean) => on ? [...new Set([...list, k])] : list.filter((x) => x !== k)
  const intakeErr = s.intake.find((i) => i.state === 'error')

  return (
    <div className="space-y-5 pb-4">
      <PageTitle title="Lab settings" subtitle="Every change goes to the audit log with your name" actions={<>
        
        <Button variant="secondary" icon={Undo2} disabled={!dirty} onClick={() => setV(s)}>Discard</Button>
        <Button icon={Save} disabled={!dirty} loading={save.isPending} onClick={() => save.mutate()}>Save settings</Button></>} />
      {save.error && <Card className="bg-critical-bg p-3 text-[14px] text-critical">{save.error.message}</Card>}
      {save.isSuccess && !dirty && <Card className="bg-good-bg p-3 text-[14px] text-good">Settings saved</Card>}

      <div className="grid gap-5 lg:grid-cols-2">
        <Block icon={Building2} title="Lab and sender" color="reports">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Lab name"><Input value={b.lab_name} onChange={(e) => setB({ lab_name: e.target.value })} /></Field>
            <Field label="Sender on WhatsApp"><Input value={v.sender_name} onChange={(e) => setV({ ...v, sender_name: e.target.value })} /></Field>
            <Field label="Phone patients can call"><Input value={b.phone} onChange={(e) => setB({ phone: e.target.value })} /></Field>
            <Field label="Registration number"><Input value={b.registration_no} onChange={(e) => setB({ registration_no: e.target.value })} /></Field>
          </div>
        </Block>

        <Block icon={Languages} title="Languages offered" color="aftercare">
          <div className="space-y-2">
            {(['bn', 'en', 'hi'] as const).map((l) => (
              <div key={l} className="flex items-center gap-3 rounded-xl bg-mist px-3 py-2">
                <ProgressRing value={s.wording_coverage[l] ?? 0} max={s.tests_total || 1} size={44} stroke={5} color="#8B5CF6" label={<span className="text-[11px]">{s.wording_coverage[l]}</span>} />
                <div className="flex-1 leading-tight"><b>{LANG_LABEL[l]}</b><div className="text-[12.5px] text-text3">{s.wording_coverage[l]} of {s.tests_total} tests worded</div></div>
                <Toggle checked={v.languages.includes(l)} onChange={(on) => setV({ ...v, languages: toggle(v.languages, l, on) })} />
              </div>
            ))}
            <div className="grid gap-3 pt-1 sm:grid-cols-2">
              <Field label="For a new patient"><Select value={b.default_language} onChange={(e) => setB({ default_language: e.target.value })}>
                {v.languages.map((l) => <option key={l} value={l}>{LANG_NAME[l]}</option>)}</Select></Field>
              <div className="flex items-end gap-2 pb-2"><Mic className="size-4 text-[#8B5CF6]" /><Toggle checked={b.voice_note} onChange={(x) => setB({ voice_note: x })} label="Voice note with every message" /></div>
            </div>
          </div>
        </Block>

        <Block icon={Server} title="How reports arrive" color="eldercare">
          <div className="space-y-2">
            {[{ k: 'api', label: 'Lab system', icon: Server, hint: 'Finalised reports straight from the lab system' },
              { k: 'watched_folder', label: 'Watched folder', icon: FolderOpen, hint: b.watched_folder },
              { k: 'email', label: 'Email inbox', icon: Mail, hint: b.email }].map((x) => (
              <div key={x.k} className="flex items-center gap-3 rounded-xl bg-mist px-3 py-2">
                <IconBubble icon={x.icon} color="eldercare" size="sm" solid />
                <div className="min-w-0 flex-1 leading-tight"><b>{x.label}</b><div className="truncate text-[12.5px] text-text3">{x.hint}</div></div>
                {intakeErr?.source === x.k && <Link to="/reports"><StatusChip status="critical" icon={AlertTriangle}>1 PDF failed</StatusChip></Link>}
                <Toggle checked={v.intake_methods.includes(x.k)} onChange={(on) => setV({ ...v, intake_methods: toggle(v.intake_methods, x.k, on) })} />
              </div>
            ))}
          </div>
        </Block>

        <Block icon={PauseCircle} title="Hold rules" color="infection">
          <div className="space-y-2">
            <Rule label="Value crosses its critical limit" hint="Limits are set per test in the catalogue" locked><Toggle checked onChange={() => {}} /></Rule>
            <Rule label="Sharp change since the last report" hint="Sharp = [LIMIT] per test"><Toggle checked={hr.sharp_change} onChange={(x) => setH({ sharp_change: x })} /></Rule>
            <Rule label="Reader unsure of a value" hint="Waits as Needs a check"><Toggle checked={hr.unsure} onChange={(x) => setH({ unsure: x })} /></Rule>
            <div className="grid gap-3 pt-1 sm:grid-cols-2">
              <Field label="Who can release"><Select value={hr.release_by} onChange={(e) => setH({ release_by: e.target.value })}>
                <option value="any_pathologist">Any pathologist</option><option value="lab_manager">Lab manager only</option></Select></Field>
              <Field label="Not released in (minutes)"><Input type="number" value={hr.escalate_minutes} onChange={(e) => setH({ escalate_minutes: +e.target.value })} /></Field>
            </div>
            <div className="flex items-center gap-2 rounded-xl bg-watch-bg px-3 py-2 text-[13.5px] text-watch"><BellRing className="size-4" />Then also alert <b>{hr.escalate_to}</b></div>
          </div>
        </Block>
      </div>
    </div>
  )
}

function Block({ icon, title, color, children }: { icon: typeof Server; title: string; color: 'reports' | 'aftercare' | 'eldercare' | 'infection'; children: ReactNode }) {
  return (
    <Card className="p-5">
      <div className="mb-4 flex items-center gap-3"><IconBubble icon={icon} color={color} size="sm" solid /><h2 className="text-[17px]">{title}</h2></div>
      {children}
    </Card>
  )
}

function Rule({ label, hint, locked, children }: { label: string; hint: string; locked?: boolean; children: ReactNode }) {
  return (
    <div className="flex items-center gap-3 rounded-xl bg-mist px-3 py-2">
      <div className="flex-1 leading-tight"><b className="text-[14px]">{label}</b><div className="text-[12.5px] text-text3">{hint}</div></div>
      {locked ? <span className="inline-flex items-center gap-1 rounded-full bg-[#F1EAFF] px-2.5 py-1 text-[12px] font-semibold text-[#6d28d9]"><Lock className="size-3.5" />Always on</span> : children}
    </div>
  )
}
