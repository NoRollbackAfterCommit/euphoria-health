import { useQuery } from '@tanstack/react-query'
import { AlarmClock, ArrowRight, CalendarClock, ChevronRight, CircleDashed, FileStack, Landmark, ListChecks, MessageSquareWarning, Plus, ReceiptIndianRupee, ShieldCheck, Hospital } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Async, Avatar, Button, Card, Chip, EmptyState, ModuleHero, ProgressRing, clsx } from '../../../components/ui'
import { api } from '../../../lib/api'
import { KIND, READY, ReadyChip, SchemeChip, dischargeLabel, type Header, type Readiness } from '../lib'

type Row = Header & { next_step: string; documents: { total: number; present: number } }
type Summary = { open: number; not_ready: number; needs_fixes: number; ready: number; discharge_today: number; open_queries: number
  next: (Header & { fix_count: number; by_kind: Record<string, number> }) | null }

export function Queue() {
  const [r, setR] = useState<Readiness | 'all' | 'today'>('all')
  const [scheme, setScheme] = useState<'all' | 'government' | 'private'>('all')
  const s = useQuery({ queryKey: ['claims', 'summary'], queryFn: () => api<Summary>('/claims/summary') })
  const q = useQuery({ queryKey: ['claims', 'queue'], queryFn: () => api<Row[]>('/claims/queue') })
  const d = s.data
  return (
    <div className="space-y-5">
      <ModuleHero module="claims" icon={ReceiptIndianRupee} title="Claims queue" subtitle="Every file checked before it goes to the payer"
        actions={<Link to="/claims/new"><Button variant="secondary" icon={Plus}>Start a claim</Button></Link>}
        stats={d && [
          { label: 'not ready', value: d.not_ready, icon: MessageSquareWarning }, { label: 'need fixes', value: d.needs_fixes, icon: CircleDashed },
          { label: 'ready', value: d.ready, icon: ShieldCheck }, { label: 'discharge today', value: d.discharge_today, icon: CalendarClock }]} />

      {d?.next && (
        <div className="relative overflow-hidden rounded-[20px] bg-midnight p-5 text-white">
          <div className="pointer-events-none absolute -right-10 -top-10 size-44 rounded-full bg-[#F97316]/40 blur-2xl" />
          <div className="relative flex flex-wrap items-center gap-5">
            <span className="inline-flex size-14 items-center justify-center rounded-2xl bg-gradient-to-br from-[#f97316] to-[#facc15]"><AlarmClock className="size-7" /></span>
            <div className="min-w-[220px] flex-1">
              <div className="text-[13px] text-white/70">Next discharge · {dischargeLabel(d.next)}</div>
              <div className="font-heading text-[21px]">{d.next.patient.name} · {d.next.ward}, bed {d.next.bed}</div>
            </div>
            <div className="flex flex-wrap gap-2">
              {Object.entries(d.next.by_kind).map(([k, n]) => {
                const K = KIND[k] ?? KIND.other
                return <span key={k} className="inline-flex items-center gap-1.5 rounded-xl bg-white/10 px-3 py-2 text-[13px]"><K.icon className="size-4" style={{ color: K.color }} /><b>{n}</b>{K.label.toLowerCase()}</span>
              })}
            </div>
            <Link to={`/claims/${d.next.id}/check`}><Button className="bg-gradient-to-r from-[#f97316] to-[#f59e0b] shadow-none" icon={ListChecks}>See the fix list</Button></Link>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <Chip color="claims" icon={FileStack} active={r === 'all'} onClick={() => setR('all')}>All {d?.open ?? ''}</Chip>
        {(['not_ready', 'needs_fixes', 'ready'] as Readiness[]).map((k) => (
          <Chip key={k} color="claims" icon={READY[k].icon} active={r === k} onClick={() => setR(k)}>{READY[k].label} {d?.[k] ?? ''}</Chip>
        ))}
        <Chip color="claims" icon={CalendarClock} active={r === 'today'} onClick={() => setR('today')}>Discharge today {d?.discharge_today ?? ''}</Chip>
        <span className="mx-1 h-6 w-px bg-line" />
        <Chip color="platform" active={scheme === 'all'} onClick={() => setScheme('all')}>All schemes</Chip>
        <Chip color="eldercare" icon={Landmark} active={scheme === 'government'} onClick={() => setScheme('government')}>PM-JAY</Chip>
        <Chip color="aftercare" icon={Hospital} active={scheme === 'private'} onClick={() => setScheme('private')}>Private</Chip>
      </div>

      <Async q={q}>{(rows) => {
        const shown = rows.filter((x) => (r === 'all' || (r === 'today' ? x.discharge_today : x.readiness === r))
          && (scheme === 'all' || (scheme === 'government' ? x.scheme.payer_kind === 'government' : x.scheme.payer_kind !== 'government')))
        if (!shown.length) return <Card><EmptyState icon={ShieldCheck} color="claims" title="Nothing here" hint="Claims appear when the desk starts one at admission." /></Card>
        return <div className="space-y-2">{shown.map((x) => <ClaimRow key={x.id} x={x} />)}</div>
      }}</Async>
    </div>
  )
}

function ClaimRow({ x }: { x: Row }) {
  const nav = useNavigate()
  const R = READY[x.readiness]
  const to = x.status === 'approved' || x.readiness === 'ready' ? `/claims/approve/${x.id}` : x.readiness === 'not_ready' ? `/claims/${x.id}` : `/claims/${x.id}/check`
  return (
    <div onClick={() => nav(to)} className={clsx('group flex cursor-pointer items-center gap-4 rounded-2xl border bg-white py-3 pl-3 pr-4 transition hover:-translate-y-px hover:shadow-[0_8px_20px_-12px_rgba(14,22,51,.3)]',
      x.discharge_today ? 'border-[#FDBA74] bg-gradient-to-r from-[#FFF7ED] to-white' : 'border-line')}>
      <span className="h-12 w-1.5 shrink-0 rounded-full" style={{ background: R.color }} />
      <ProgressRing value={x.documents.present} max={x.documents.total} size={50} stroke={5} color={R.color}
        label={<span className="text-[11.5px] leading-none">{x.documents.present}/{x.documents.total}</span>} />
      <Avatar name={x.patient.name} size={36} />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2"><span className="truncate font-semibold">{x.patient.name}, {x.patient.age}</span><span className="text-[12.5px] text-text3">{x.ward_code} · bed {x.bed}</span></div>
        <div className="truncate text-[13px] text-text2">{x.package.name}</div>
      </div>
      <div className="hidden lg:block"><SchemeChip s={x.scheme} /></div>
      <div className="hidden w-[170px] text-[13px] font-semibold md:block" style={{ color: x.readiness === 'ready' ? '#0c7a4d' : R.color === '#F59E0B' ? '#b45309' : '#c62839' }}>{x.next_step}</div>
      <div className={clsx('hidden w-[92px] items-center gap-1 text-[13px] font-semibold sm:flex', x.discharge_today ? 'text-[#c2410c]' : 'text-text2')}>
        <CalendarClock className="size-4" />{dischargeLabel(x)}
      </div>
      <div className="w-[118px]"><ReadyChip r={x.readiness} /></div>
      {x.owner && <span className="hidden xl:inline"><Avatar name={x.owner} size={28} /></span>}
      <ChevronRight className="size-4 text-text3 transition group-hover:translate-x-0.5" />
      <span className="sr-only"><ArrowRight /></span>
    </div>
  )
}
