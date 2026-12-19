import { useMutation, useQuery } from '@tanstack/react-query'
import { Bed, Building2, CalendarDays, Check, CreditCard, FileCheck2, Hospital, Landmark, Package, Search, Sparkles, UserRound } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Avatar, Button, Card, EmptyState, Field, Input, Loading, PageTitle, Steps, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDate } from '../../../lib/format'
import { Flash, WhoChip } from '../lib'

type P = { id: string; name: string; mrn: string; sex: string; age: number; encounter_id: string | null; bed: string | null; ward: string | null; admitted_at: string | null; doctor: string | null; has_claim: boolean }
type Pkg = { id: string; name: string; specialty: string; code: string; rate: string }
type Scheme = { id: string; key: string; name: string; payer_kind: string; kind: string; packages: Pkg[] }
type Item = { doc_type: string; label: string; who: string; when: string; stage?: string; if_missing?: string }

const SCHEME_STYLE: Record<string, { grad: string; icon: typeof Landmark }> = {
  government: { grad: 'from-[#0ea5e9] to-[#2545F5]', icon: Landmark },
  tpa: { grad: 'from-[#ec4899] to-[#8b5cf6]', icon: Building2 },
  insurer: { grad: 'from-[#f97316] to-[#f43f5e]', icon: Hospital },
}

export function StartClaim() {
  const nav = useNavigate()
  const [term, setTerm] = useState('')
  const [pt, setPt] = useState<P | null>(null)
  const [sch, setSch] = useState<Scheme | null>(null)
  const [pkg, setPkg] = useState<Pkg | null>(null)
  const [card, setCard] = useState('')
  const [dis, setDis] = useState('')
  const pats = useQuery({ queryKey: ['claims', 'patients', term], queryFn: () => api<P[]>(`/claims/patients?q=${encodeURIComponent(term)}`) })
  const schemes = useQuery({ queryKey: ['claims', 'schemes'], queryFn: () => api<{ schemes: Scheme[] }>('/claims/schemes') })
  const preview = useQuery({ queryKey: ['claims', 'preview', pkg?.id], enabled: !!pkg,
    queryFn: () => post<{ rule_pack: string; version: number; items: Item[] }>('/claims/checklist-preview', { package_id: pkg!.id }), retry: false })
  const create = useMutation({
    mutationFn: () => post<{ id: string }>('/claims', { patient_id: pt!.id, encounter_id: pt!.encounter_id, scheme_id: sch!.id, package_id: pkg!.id,
      card_or_policy_no: card || null, expected_discharge_on: dis || null }),
    onSuccess: (r) => nav(`/claims/${r.id}`),
  })
  const step = !pt ? 0 : !sch ? 1 : !pkg ? 2 : 3
  const byWho = (preview.data?.items ?? []).reduce<Record<string, Item[]>>((a, it) => ((a[it.who] ??= []).push(it), a), {})

  return (
    <div className="space-y-5">
      <PageTitle title="Start a claim" subtitle="Patient, scheme, package — the checklist follows" back={{ to: '/claims', label: 'claims queue' }} />
      <Card className="px-5 py-4"><Steps steps={['Patient', 'Scheme', 'Package', 'Checklist']} current={step} color="claims" /></Card>

      <div className="grid gap-5 lg:grid-cols-[1.1fr_1fr]">
        <div className="space-y-5">
          {/* 1 patient */}
          <Card className="p-5">
            <SectionHead n={1} icon={UserRound} title="Patient" done={!!pt} />
            {pt ? (
              <Picked onChange={() => { setPt(null); setSch(null); setPkg(null) }}>
                <Avatar name={pt.name} size={40} />
                <div><div className="font-semibold">{pt.name}, {pt.age}</div><div className="text-[13px] text-text2">{pt.mrn} · {pt.ward}, bed {pt.bed}</div></div>
              </Picked>
            ) : (
              <>
                <div className="relative mt-3"><Search className="absolute left-3 top-3 size-4 text-text3" />
                  <Input className="pl-9" placeholder="Name, MRN or bed" value={term} onChange={(e) => setTerm(e.target.value)} /></div>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  {pats.isLoading && <Loading />}
                  {pats.data?.slice(0, 8).map((p) => (
                    <button key={p.id} onClick={() => setPt(p)} disabled={p.has_claim}
                      className={clsx('flex items-center gap-3 rounded-xl border p-3 text-left transition', p.has_claim ? 'border-line bg-mist opacity-60' : 'border-line bg-white hover:border-[#F59E0B] hover:shadow-sm')}>
                      <Avatar name={p.name} size={34} />
                      <div className="min-w-0 flex-1"><div className="truncate font-semibold">{p.name}, {p.age}</div>
                        <div className="flex items-center gap-1 text-[12.5px] text-text2"><Bed className="size-3.5 shrink-0" /><span className="truncate">{p.ward ?? 'Not admitted'}{p.bed && `, ${p.bed}`}</span></div></div>
                      {p.has_claim && <span className="shrink-0 rounded-full bg-[#FEF3C7] px-2 py-0.5 text-[11px] font-semibold text-[#b45309]">Has claim</span>}
                    </button>
                  ))}
                </div>
              </>
            )}
          </Card>

          {/* 2 scheme */}
          <Card className={clsx('p-5', !pt && 'opacity-50')}>
            <SectionHead n={2} icon={CreditCard} title="Scheme or insurer" done={!!sch} />
            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              {schemes.data?.schemes.map((s) => {
                const st = SCHEME_STYLE[s.payer_kind] ?? SCHEME_STYLE.insurer
                const on = sch?.id === s.id
                return (
                  <button key={s.id} disabled={!pt} onClick={() => { setSch(s); setPkg(null) }}
                    className={clsx('relative overflow-hidden rounded-2xl bg-gradient-to-br p-4 text-left text-white transition', st.grad, on ? 'ring-4 ring-[#F59E0B]/50' : 'opacity-90 hover:opacity-100')}>
                    <st.icon className="absolute -bottom-2 -right-2 size-16 text-white/20" />
                    {on && <span className="absolute right-2 top-2 inline-flex size-6 items-center justify-center rounded-full bg-white text-[#b45309]"><Check className="size-4" /></span>}
                    <st.icon className="size-6" />
                    <div className="mt-2 font-heading text-[16px] leading-5">{s.name}</div>
                    <div className="text-[12px] text-white/80">{s.kind} · {s.packages.length} packages</div>
                  </button>
                )
              })}
            </div>
            {sch && (
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                <Field label={sch.payer_kind === 'government' ? 'Card number' : 'Policy number'}><Input value={card} onChange={(e) => setCard(e.target.value)} placeholder="[CARD NO]" /></Field>
                <Field label="Expected discharge"><Input type="date" value={dis} onChange={(e) => setDis(e.target.value)} /></Field>
              </div>
            )}
          </Card>

          {/* 3 package */}
          <Card className={clsx('p-5', !sch && 'opacity-50')}>
            <SectionHead n={3} icon={Package} title="Package" done={!!pkg} />
            <div className="mt-3 space-y-2">
              {(sch?.packages ?? []).map((p) => (
                <button key={p.id} onClick={() => setPkg(p)}
                  className={clsx('flex w-full items-center gap-3 rounded-xl border p-3 text-left transition', pkg?.id === p.id ? 'border-[#F59E0B] bg-[#FFFBEB]' : 'border-line hover:bg-mist')}>
                  <span className={clsx('inline-flex size-9 items-center justify-center rounded-xl', pkg?.id === p.id ? 'bg-[#F59E0B] text-white' : 'bg-[#FEF3C7] text-[#b45309]')}><Package className="size-4.5" /></span>
                  <div className="flex-1"><div className="font-semibold">{p.name}</div><div className="text-[12.5px] text-text2">{p.specialty}</div></div>
                  <span className="text-[12px] font-semibold text-[#b45309]">{p.code}</span>
                </button>
              ))}
              {!sch && <div className="text-[13px] text-text3">Choose a scheme first.</div>}
            </div>
          </Card>
        </div>

        {/* 4 checklist preview */}
        <div className="space-y-4 lg:sticky lg:top-4 lg:self-start">
          <Card className="overflow-hidden">
            <div className="flex items-center gap-3 bg-gradient-to-r from-[#f59e0b] to-[#f97316] px-5 py-4 text-white">
              <FileCheck2 className="size-6" />
              <div className="flex-1"><div className="font-heading text-[18px]">Document checklist</div>
                <div className="text-[12.5px] text-white/85">{preview.data ? `${preview.data.items.length} documents · rule version ${preview.data.version}` : 'Appears when a package is chosen'}</div></div>
              {preview.data && <span className="font-heading text-[30px]">{preview.data.items.length}</span>}
            </div>
            <div className="p-4">
              {!pkg && <EmptyState icon={FileCheck2} color="claims" title="No package yet" hint="Pick a package to see what the payer needs." />}
              {preview.isLoading && <Loading />}
              {preview.error && <Flash tone="bad" msg={(preview.error as Error).message} />}
              {Object.entries(byWho).map(([who, items]) => (
                <div key={who} className="mb-3">
                  <div className="mb-1.5 flex items-center gap-2"><WhoChip who={who} /><span className="text-[12px] text-text3">{items.length}</span></div>
                  <div className="flex flex-wrap gap-1.5">
                    {items.map((it) => <span key={it.doc_type} className="rounded-lg bg-mist px-2.5 py-1 text-[12.5px]">{it.label}</span>)}
                  </div>
                </div>
              ))}
            </div>
          </Card>
          {pt && sch && pkg && (
            <Card className="p-4">
              <div className="mb-3 grid grid-cols-3 gap-2 text-center text-[12px]">
                <Sum icon={UserRound} label={pt.name} /><Sum icon={CreditCard} label={sch.name} /><Sum icon={CalendarDays} label={dis ? fmtDate(dis) : 'No date'} />
              </div>
              {create.error && <div className="mb-2"><Flash tone="bad" msg={(create.error as Error).message} /></div>}
              <Button className="w-full" icon={Sparkles} loading={create.isPending} disabled={!preview.data} onClick={() => create.mutate()}>Start the claim file</Button>
              <p className="mt-2 text-center text-[12px] text-text3">Ward documents become nurse tasks automatically</p>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}

function SectionHead({ n, icon: Icon, title, done }: { n: number; icon: typeof Search; title: string; done: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <span className={clsx('inline-flex size-8 items-center justify-center rounded-full text-[14px] font-bold', done ? 'bg-good text-white' : 'bg-[#FEF3C7] text-[#b45309]')}>
        {done ? <Check className="size-4.5" /> : n}</span>
      <Icon className="size-5 text-[#F59E0B]" /><span className="font-heading text-[17px]">{title}</span>
    </div>
  )
}
function Picked({ children, onChange }: { children: React.ReactNode; onChange: () => void }) {
  return <div className="mt-3 flex items-center gap-3 rounded-xl bg-[#FFFBEB] p-3 ring-1 ring-[#FDE68A]">{children}<button className="ml-auto text-[13px] font-semibold text-cobalt-text hover:underline" onClick={onChange}>Change</button></div>
}
function Sum({ icon: Icon, label }: { icon: typeof Search; label: string }) {
  return <div className="rounded-xl bg-mist px-2 py-2"><Icon className="mx-auto mb-1 size-4 text-[#F59E0B]" /><div className="truncate font-semibold">{label}</div></div>
}
