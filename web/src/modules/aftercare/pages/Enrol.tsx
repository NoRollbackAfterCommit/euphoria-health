import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, BedDouble, CalendarCheck, CalendarDays, CheckCircle2, Mic, Moon, Phone, Save, ShieldCheck, Sun, Sunset, UserPlus, Users } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Avatar, Button, Card, Chip, EmptyState, Field, Input, PageTitle, Panel, SourceChip, StatusChip, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDate } from '../../../lib/format'
import { Choice } from './RedFlagTask'
import { LANG, PINK, conditionIcon, type Patient } from '../lib'

type Cand = {
  encounter_id: string; patient: Patient; language: string; ward: string | null; bed: string | null; admitted_at: string; discharged_at: string | null
  phone: string | null; phone_source: string; phone_check: boolean; family: { name: string; relation: string; phone: string } | null
}
type Proto = { id: string; name: string; condition_key: string; call_days: number[]; script_version: number | null; questions: number }
const TIMES = [{ v: 'morning', label: 'Morning', icon: Sun, h: 10 }, { v: 'afternoon', label: 'Afternoon', icon: Sunset, h: 14 }, { v: 'evening', label: 'Evening', icon: Moon, h: 18 }] as const
const ROUTES = [{ v: 'care_coordinator', label: 'Care coordinator' }, { v: 'consultant', label: 'Consultant' }, { v: 'ward_nurse', label: 'Ward nurse' }]

export function Enrol() {
  const c = useQuery({ queryKey: ['aftercare', 'candidates'], queryFn: () => api<Cand[]>('/aftercare/enrol/candidates') })
  const p = useQuery({ queryKey: ['aftercare', 'protocols'], queryFn: () => api<Proto[]>('/aftercare/protocols') })
  const [sel, setSel] = useState<string | null>(null)
  return (
    <div className="space-y-5">
      <PageTitle title="Enrol a patient at discharge" subtitle="Consent, language, phone and the call plan" />
      <Async q={c}>{(cands) => cands.length === 0 ? <EmptyState color="aftercare" icon={UserPlus} title="Everyone going home is enrolled" /> : (
        <div className="grid gap-5 xl:grid-cols-[320px_minmax(0,1fr)]">
          <div className="space-y-2">
            <div className="px-1 text-[13px] font-semibold text-text2">Going home</div>
            {cands.map((x) => (
              <button key={x.encounter_id} type="button" onClick={() => setSel(x.encounter_id)}
                className={clsx('flex w-full cursor-pointer items-center gap-3 rounded-2xl border bg-white p-3 text-left transition hover:shadow-sm',
                  (sel ?? cands[0].encounter_id) === x.encounter_id ? 'border-[#EC4899] ring-2 ring-[#EC4899]/20' : 'border-line')}>
                <Avatar name={x.patient.name} size={38} />
                <div className="min-w-0 flex-1">
                  <div className="truncate font-semibold">{x.patient.name}, {x.patient.age}</div>
                  <div className="flex items-center gap-1 truncate text-[12.5px] text-text3"><BedDouble className="size-3.5 shrink-0" /><span className="truncate">{x.ward} · {x.bed}</span></div>
                </div>
                {x.discharged_at ? <StatusChip status="info">Home {fmtDate(x.discharged_at).slice(0, 6)}</StatusChip> : <StatusChip status="watch">Today</StatusChip>}
              </button>
            ))}
          </div>
          {p.data && <Form key={sel ?? cands[0].encounter_id} cand={cands.find((x) => x.encounter_id === (sel ?? cands[0].encounter_id))!} protos={p.data} />}
        </div>
      )}</Async>
    </div>
  )
}

function Form({ cand, protos }: { cand: Cand; protos: Proto[] }) {
  const nav = useNavigate()
  const qc = useQueryClient()
  const [consent, setConsent] = useState<null | 'spoken' | 'signed'>(null)
  const [lang, setLang] = useState(cand.language)
  const [time, setTime] = useState<'morning' | 'afternoon' | 'evening'>('morning')
  const [phone, setPhone] = useState(cand.phone ?? '')
  const [phoneOk, setPhoneOk] = useState(false)
  const [fam, setFam] = useState(cand.family?.phone ?? '')
  const [proto, setProto] = useState<string>(protos.find((x) => x.condition_key === 'general')?.id ?? protos[0]?.id)
  const [visit, setVisit] = useState(() => new Date(Date.now() + 10 * 864e5).toISOString().slice(0, 10))
  const [routes, setRoutes] = useState<string[]>(['care_coordinator'])
  useEffect(() => setPhoneOk(false), [phone])
  const pr = protos.find((x) => x.id === proto)
  const base = useMemo(() => new Date(cand.discharged_at ?? Date.now()), [cand])
  const save = useMutation({
    mutationFn: (draft: boolean) => post<{ id: string }>('/aftercare/enrolments', {
      encounter_id: cand.encounter_id, consent: consent ? { given_by: 'patient', method: consent, language: lang } : null, language: lang,
      best_time: time, phone, family_phone: fam || null, protocol_id: proto, follow_up_on: visit, red_flags_to: routes, draft,
    }),
    onSuccess: (r) => { qc.invalidateQueries({ queryKey: ['aftercare'] }); nav(`/aftercare/patient/${r.id}`) },
  })
  const can = consent && phone && proto && phoneOk

  return (
    <div className="space-y-5">
      <Card className="flex flex-wrap items-center gap-4 p-5" style={{ background: 'linear-gradient(135deg,#FDE7F3,#fff 60%)' }}>
        <Avatar name={cand.patient.name} size={52} />
        <div className="flex-1">
          <div className="font-heading text-[20px]">{cand.patient.name}, {cand.patient.age}</div>
          <div className="text-[13.5px] text-text2">{cand.patient.mrn} · {cand.ward}, bed {cand.bed}</div>
        </div>
        {consent ? <StatusChip status="good" icon={ShieldCheck}>Consent recorded · {consent}</StatusChip> : (
          <div className="flex gap-2">
            <Button icon={Mic} onClick={() => setConsent('spoken')} className="!bg-[#EC4899] hover:!bg-[#db2777]">Record spoken consent</Button>
            <Button variant="secondary" onClick={() => setConsent('signed')}>Signed form</Button>
          </div>
        )}
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Language and time" color="aftercare" icon={CalendarDays}>
          <div className="grid grid-cols-3 gap-2">
            {(['bn', 'hi', 'en'] as const).map((l) => (
              <button key={l} type="button" onClick={() => setLang(l)}
                className={clsx('cursor-pointer rounded-2xl border-2 py-3 text-[17px] font-bold transition', lang === l ? 'border-[#8B5CF6] bg-[#8B5CF6] text-white' : 'border-line hover:border-strong-line')}>{LANG[l]}</button>
            ))}
          </div>
          <div className="mt-3 grid grid-cols-3 gap-2">
            {TIMES.map((t) => <Choice key={t.v} on={time === t.v} onClick={() => setTime(t.v)} icon={t.icon} label={t.label} hex="#F59E0B" />)}
          </div>
        </Panel>
        <Panel title="Phones" color="aftercare" icon={Phone}>
          <div className="space-y-3">
            <Field label="Patient phone">
              <div className="flex items-center gap-2">
                <Input value={phone} onChange={(e) => setPhone(e.target.value)} className={clsx(!phoneOk && 'border-watch')} />
                {phoneOk ? <StatusChip status="good">Checked</StatusChip> : <Button size="sm" variant="secondary" icon={AlertTriangle} onClick={() => setPhoneOk(true)} className="shrink-0 whitespace-nowrap">Check this</Button>}
              </div>
            </Field>
            <div className="-mt-1 flex items-center gap-2 text-[12.5px] text-text3">Read by local AI from <SourceChip>{cand.phone_source}</SourceChip></div>
            <Field label={cand.family ? `Family · ${cand.family.name}, ${cand.family.relation}` : 'Family phone'}>
              <Input value={fam} onChange={(e) => setFam(e.target.value)} placeholder="[PHONE]" />
            </Field>
          </div>
        </Panel>
      </div>

      <Panel title="Condition and call plan" color="aftercare" icon={CalendarCheck}>
        <div className="grid grid-cols-2 gap-2 md:grid-cols-3 2xl:grid-cols-4">
          {protos.map((x) => {
            const Icon = conditionIcon(x.name)
            const on = proto === x.id
            return (
              <button key={x.id} type="button" onClick={() => setProto(x.id)}
                className={clsx('flex cursor-pointer items-center gap-2.5 rounded-2xl border-2 p-3 text-left transition', on ? 'border-[#EC4899] bg-[#FDE7F3]' : 'border-line hover:border-strong-line')}>
                <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-xl text-white" style={{ background: on ? PINK : '#F9A8D4' }}><Icon className="size-5" /></span>
                <span className="min-w-0"><span className="block text-[13.5px] font-semibold leading-5">{x.name}</span><span className="text-[12px] text-text3">{x.questions} questions · v{x.script_version}</span></span>
              </button>
            )
          })}
        </div>
        {pr && (
          <div className="mt-5">
            <div className="mb-2 text-[13px] font-semibold text-text2">Calls they will get</div>
            <div className="flex flex-wrap items-stretch gap-0">
              {pr.call_days.map((d, i) => {
                const when = new Date(base.getTime() + d * 864e5)
                when.setHours(TIMES.find((t) => t.v === time)!.h, 0)
                return (
                  <div key={d} className="flex items-center">
                    {i > 0 && <span className="h-1 w-8 rounded-full bg-[#F9A8D4]" />}
                    <div className="rounded-2xl bg-gradient-to-br from-[#EC4899] to-[#8B5CF6] px-4 py-3 text-white shadow-md">
                      <div className="text-[12px] opacity-85">Day {d}</div>
                      <div className="font-heading text-[16px]">{when.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}</div>
                      <div className="text-[12px] opacity-85">{when.toLocaleTimeString('en-IN', { hour: 'numeric' })} · {LANG[lang]}</div>
                    </div>
                  </div>
                )
              })}
              <div className="flex items-center"><span className="h-1 w-8 rounded-full bg-[#BAE6FD]" />
                <div className="rounded-2xl border-2 border-[#0EA5E9] bg-[#E0F4FE] px-4 py-2.5">
                  <div className="text-[12px] text-[#0369a1]">Follow-up visit</div>
                  <input type="date" value={visit} onChange={(e) => setVisit(e.target.value)} className="bg-transparent font-heading text-[15px] outline-none" />
                </div>
              </div>
            </div>
          </div>
        )}
        <div className="mt-5 flex flex-wrap items-center gap-2">
          <span className="mr-1 inline-flex items-center gap-1 text-[13px] font-semibold text-text2"><Users className="size-4" />Red flags go to</span>
          {ROUTES.map((r) => <Chip key={r.v} color="aftercare" active={routes.includes(r.v)} onClick={() => setRoutes((x) => x.includes(r.v) ? x.filter((y) => y !== r.v) : [...x, r.v])}>{r.label}</Chip>)}
        </div>
      </Panel>

      <Card className="sticky bottom-4 z-10 flex flex-wrap items-center gap-3 px-5 py-3.5 shadow-[0_12px_32px_-12px_rgba(14,22,51,.35)]">
        <div className="flex flex-1 flex-wrap gap-2 text-[13px]">
          <Need ok={!!consent} label="Consent" /><Need ok={phoneOk} label="Phone checked" /><Need ok={!!proto} label="Protocol" />
        </div>
        <Button variant="secondary" icon={Save} loading={save.isPending && save.variables === true} onClick={() => save.mutate(true)}>Save, finish later</Button>
        <Button icon={UserPlus} disabled={!can} loading={save.isPending && save.variables === false} onClick={() => save.mutate(false)} className="!bg-[#EC4899] hover:!bg-[#db2777]">Enrol and schedule calls</Button>
      </Card>
      {save.error && <div className="text-[13px] text-critical">{(save.error as Error).message}</div>}
    </div>
  )
}

function Need({ ok, label }: { ok: boolean; label: string }) {
  return <span className={clsx('inline-flex h-7 items-center gap-1 rounded-full px-2.5 font-semibold', ok ? 'bg-good-bg text-good' : 'bg-mist text-text3')}>
    {ok ? <CheckCircle2 className="size-3.5" /> : <span className="size-3 rounded-full border-2 border-current" />}{label}</span>
}
