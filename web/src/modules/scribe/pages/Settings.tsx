import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Apple, BellRing, CheckCircle2, Clock, Laptop, MessageSquareQuote, Monitor, Plug, Printer, Send, Settings2, Smartphone, Trash2, UserPlus, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Async, Avatar, Button, Field, Input, Modal, ModuleHero, Panel, StatusChip, Textarea, clsx } from '../../../components/ui'
import { api, del, post, put } from '../../../lib/api'
import { ago } from '../../../lib/format'

type Dev = { id: string; platform: string; app_version: string; last_seen_at: string | null }
type Doc = { id: string; full_name: string; phone: string; status: string; last_sign_in_at: string | null; device: Dev | null; state: 'paired' | 'update' | 'invited' }
type S = { audio_keep_days: number; consent_wording: Record<string, string>; default_template: string | null
  export: { address: string | null; printer: string | null; format: string | null; connected: boolean; status: string; last_exchange_at: string | null; last_error: string | null }
  doctors: Doc[]; room_devices: (Dev & { state: string })[]; latest_app: string }

const KEEP = [
  { d: 0, label: 'Delete on sign', hex: '#14B8A6', hint: 'Safest' },
  { d: 7, label: '7 days', hex: '#0EA5E9', hint: '' },
  { d: 30, label: '30 days', hex: '#8B5CF6', hint: '' },
  { d: 90, label: '90 days', hex: '#EC4899', hint: 'Needs a reason' },
]
const DSTATE = { paired: ['good', 'Paired'], update: ['watch', 'Update app'], invited: ['neutral', 'Invited'] } as const
const platIcon = (p?: string) => (p === 'ios' ? Apple : p === 'desktop' ? Monitor : p === 'android' ? Smartphone : Laptop)

export function Settings() {
  const q = useQuery({ queryKey: ['scribe', 'settings'], queryFn: () => api<S>('/scribe/settings') })
  return (
    <div className="space-y-5">
      <ModuleHero module="scribe" icon={Settings2} title="Scribe settings" subtitle="Doctors, recordings, consent words and where signed notes go"
        stats={q.data ? [{ label: 'Doctors', value: q.data.doctors.length, icon: UserPlus }, { label: 'Recordings kept', value: q.data.audio_keep_days ? `${q.data.audio_keep_days} d` : 'None', icon: Clock }] : undefined} />
      <Async q={q}>{(d) => <Body d={d} />}</Async>
    </div>
  )
}

function Body({ d }: { d: S }) {
  const qc = useQueryClient()
  const [keep, setKeep] = useState(d.audio_keep_days)
  const [words, setWords] = useState(d.consent_wording)
  const [address, setAddress] = useState(d.export.address ?? '')
  const [printer, setPrinter] = useState(d.export.printer ?? '')
  const [invite, setInvite] = useState(false)
  const [test, setTest] = useState<{ ok: boolean; message: string } | null>(null)
  const reset = () => { setKeep(d.audio_keep_days); setWords(d.consent_wording); setAddress(d.export.address ?? ''); setPrinter(d.export.printer ?? '') }
  useEffect(reset, [d]) // eslint-disable-line react-hooks/exhaustive-deps
  const dirty = keep !== d.audio_keep_days || JSON.stringify(words) !== JSON.stringify(d.consent_wording) || address !== (d.export.address ?? '') || printer !== (d.export.printer ?? '')
  const inv = () => qc.invalidateQueries({ queryKey: ['scribe', 'settings'] })
  const save = useMutation({ mutationFn: () => put('/scribe/settings', { audio_keep_days: keep, consent_wording: words, address, printer }), onSuccess: inv })
  const testNote = useMutation({ mutationFn: () => post<{ ok: boolean; message: string }>('/scribe/settings/test-note'), onSuccess: setTest })
  const remind = useMutation({ mutationFn: (id: string) => post(`/scribe/settings/doctors/${id}/remind`) })
  const unpair = useMutation({ mutationFn: (id: string) => del(`/scribe/settings/doctors/${id}/devices`), onSuccess: inv })

  return (
    <>
      <Panel title="Doctors and devices" color="scribe" icon={Smartphone} action={<Button size="sm" icon={UserPlus} onClick={() => setInvite(true)}>Invite doctor</Button>}>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {d.doctors.map((doc) => {
            const [st, label] = DSTATE[doc.state]
            const P = platIcon(doc.device?.platform)
            return (
              <div key={doc.id} className="rounded-2xl border border-line p-3.5">
                <div className="flex items-center gap-3">
                  <Avatar name={doc.full_name} size={40} />
                  <div className="min-w-0 flex-1"><div className="truncate font-semibold">{doc.full_name}</div><div className="text-[12.5px] text-text3">{doc.phone}</div></div>
                  <StatusChip status={st}>{label}</StatusChip>
                </div>
                <div className="mt-3 flex items-center gap-2 rounded-xl bg-mist px-3 py-2 text-[13px]">
                  <P className="size-4 text-[#0f766e]" />
                  {doc.device ? <><span className="font-semibold">{({ ios: 'iPhone', android: 'Android', desktop: 'Computer' } as Record<string, string>)[doc.device.platform] ?? doc.device.platform}</span><span className="text-text3">v{doc.device.app_version}</span><span className="flex-1" /><span className="text-text3">{ago(doc.device.last_seen_at)}</span></>
                    : <span className="text-text3">No phone paired yet</span>}
                </div>
                <div className="mt-2 flex gap-1.5">
                  {doc.state === 'invited' && <Button size="sm" variant="secondary" icon={BellRing} onClick={() => remind.mutate(doc.id)}>{remind.isSuccess && remind.variables === doc.id ? 'Reminded' : 'Remind'}</Button>}
                  {doc.device && <Button size="sm" variant="ghost" icon={Trash2} onClick={() => unpair.mutate(doc.id)}>Remove phone</Button>}
                </div>
              </div>
            )
          })}
          {d.room_devices.map((r) => (
            <div key={r.id} className="rounded-2xl border border-dashed border-line p-3.5">
              <div className="flex items-center gap-3">
                <span className="inline-flex size-10 items-center justify-center rounded-full bg-[#DCFAF5] text-[#0f766e]"><Monitor className="size-5" /></span>
                <div className="flex-1"><div className="font-semibold">Room computer</div><div className="text-[12.5px] text-text3">v{r.app_version} · {ago(r.last_seen_at)}</div></div>
                <StatusChip status={r.state === 'paired' ? 'good' : 'watch'}>{r.state === 'paired' ? 'Paired' : 'Update app'}</StatusChip>
              </div>
            </div>
          ))}
        </div>
        <div className="mt-2 text-[12.5px] text-text3">Latest app: v{d.latest_app}</div>
      </Panel>

      <Panel title="Keep recordings for" color="scribe" icon={Clock}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {KEEP.map((k) => (
            <button key={k.d} type="button" onClick={() => setKeep(k.d)}
              className={clsx('cursor-pointer rounded-2xl border-2 p-4 text-left transition', keep === k.d ? 'shadow-md' : 'border-line hover:border-strong-line')}
              style={keep === k.d ? { borderColor: k.hex, background: `${k.hex}12` } : undefined}>
              <div className="flex items-center gap-2"><span className="inline-flex size-9 items-center justify-center rounded-xl text-white" style={{ background: k.hex }}>{k.d === 0 ? <Trash2 className="size-4.5" /> : <Clock className="size-4.5" />}</span>
                {keep === k.d && <CheckCircle2 className="ml-auto size-5" style={{ color: k.hex }} />}</div>
              <div className="mt-2 font-heading text-[17px]">{k.label}</div>
              {k.hint && <div className="text-[12.5px] text-text3">{k.hint}</div>}
            </button>
          ))}
        </div>
        <div className="mt-3 text-[12.5px] text-text3">The note and transcript stay. Only the sound file is removed.</div>
      </Panel>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="What the doctor reads out for consent" color="scribe" icon={MessageSquareQuote}>
          <div className="space-y-3">
            {(['bn', 'en'] as const).map((l) => (
              <Field key={l} label={l === 'bn' ? 'বাংলা' : 'English'}>
                <Textarea value={words[l] ?? ''} onChange={(e) => setWords({ ...words, [l]: e.target.value })} className="min-h-20" />
              </Field>
            ))}
          </div>
        </Panel>
        <Panel title="Where signed notes go" color="scribe" icon={Plug}
          action={<StatusChip status={d.export.connected ? 'good' : 'critical'} icon={d.export.connected ? CheckCircle2 : XCircle}>{d.export.connected ? 'Connected' : 'Not connected'}</StatusChip>}>
          <div className="space-y-3">
            <Field label="Clinic software address"><Input value={address} onChange={(e) => setAddress(e.target.value)} /></Field>
            <Field label="Desk printer"><div className="relative"><Printer className="absolute left-3 top-3 size-4 text-text3" /><Input value={printer} onChange={(e) => setPrinter(e.target.value)} className="pl-9" /></div></Field>
            <div className="flex flex-wrap items-center gap-2 text-[13px] text-text3">
              <span>Format {d.export.format ?? '—'}</span><span>·</span><span>Last note {ago(d.export.last_exchange_at)}</span>
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" variant="secondary" icon={Send} loading={testNote.isPending} onClick={() => testNote.mutate()}>Send a test note</Button>
              {test && <StatusChip status={test.ok ? 'good' : 'critical'}>{test.message}</StatusChip>}
            </div>
          </div>
        </Panel>
      </div>

      <div className="sticky bottom-4 z-10 flex items-center gap-3 rounded-2xl border border-line bg-white/95 px-5 py-3 shadow-[0_12px_32px_-16px_rgba(14,22,51,.35)] backdrop-blur">
        <span className="flex-1 text-[14px]">{dirty ? <b>Unsaved changes</b> : save.isSuccess ? <span className="text-good font-semibold">Saved</span> : <span className="text-text3">No changes</span>}</span>
        {save.error && <span className="text-[13px] text-critical">{(save.error as Error).message}</span>}
        <Button variant="ghost" disabled={!dirty} onClick={reset}>Discard</Button>
        <Button disabled={!dirty} loading={save.isPending} onClick={() => save.mutate()} className="!bg-[#14B8A6]">Save</Button>
      </div>
      {invite && <InviteModal onClose={() => setInvite(false)} />}
    </>
  )
}

function InviteModal({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient()
  const [name, setName] = useState('Dr. ')
  const [phone, setPhone] = useState('')
  const go = useMutation({ mutationFn: () => post('/scribe/settings/doctors', { full_name: name, phone }), onSuccess: () => { qc.invalidateQueries({ queryKey: ['scribe', 'settings'] }); onClose() } })
  return (
    <Modal open onClose={onClose} title="Invite a doctor"
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button disabled={name.length < 5 || phone.length < 10} loading={go.isPending} onClick={() => go.mutate()}>Send invite</Button></>}>
      <div className="space-y-3">
        <Field label="Name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Mobile number" help="They get an SMS to install the app" error={go.error ? (go.error as Error).message : undefined}><Input value={phone} onChange={(e) => setPhone(e.target.value)} /></Field>
      </div>
    </Modal>
  )
}
