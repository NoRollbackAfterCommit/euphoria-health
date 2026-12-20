import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, Ban, Building2, CheckCircle2, Landmark, Scissors, Send, TrendingDown, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { Async, Card, Chip, ModuleHero, clsx, statusTone } from '../../../components/ui'
import { BarsChart, Donut } from '../../../components/charts'
import { api } from '../../../lib/api'

type Dept = { department: string; sent: number; came_back: number; rate: number; main_reason: string; amount_at_risk: string }
type Out = { period: number; payer: string; sent: number; came_back: number; reasons: { code: string; label: string; count: number }[]; departments: Dept[]
  focus: Dept | null; amount_at_risk: string; open_to_appeal: number; split: { settled: number; deducted: number; rejected: number } }

const REASON_COLOR: Record<string, string> = { missing_doc: '#D92D20', mismatch: '#7A5AC8', outside_package: '#D9822B', signature: '#B5527A', late_query: '#3A7CC0' }
/** Share of claims sent back: 20%+ critical, 10–19% watch, under 10% good. */
const rateTone = (r: number) => statusTone[r >= 20 ? 'critical' : r >= 10 ? 'watch' : 'good']

export function Outcomes() {
  const [period, setPeriod] = useState(90)
  const [payer, setPayer] = useState('all')
  const q = useQuery({ queryKey: ['claims', 'outcomes', period, payer], queryFn: () => api<Out>(`/claims/outcomes/summary?period=${period}&payer=${payer}`) })
  const d = q.data
  return (
    <div className="space-y-5">
      <ModuleHero module="claims" icon={TrendingDown} title="Rejections and deductions" subtitle="Why files come back, and where to act"
        stats={d && [{ label: 'files sent', value: d.sent, icon: Send }, { label: 'came back', value: d.came_back, icon: Undo2 },
          { label: 'return rate', value: `${d.sent ? Math.round((d.came_back / d.sent) * 100) : 0}%`, icon: TrendingDown }, { label: 'open to appeal', value: d.open_to_appeal, icon: AlertTriangle }]} />
      <div className="flex flex-wrap gap-2">
        {[30, 90, 180].map((p) => <Chip key={p} color="claims" active={period === p} onClick={() => setPeriod(p)}>{p} days</Chip>)}
        <span className="mx-1 h-6 w-px bg-line" />
        <Chip color="platform" active={payer === 'all'} onClick={() => setPayer('all')}>All payers</Chip>
        <Chip color="eldercare" icon={Landmark} active={payer === 'government'} onClick={() => setPayer('government')}>Government</Chip>
        <Chip color="aftercare" icon={Building2} active={payer === 'private'} onClick={() => setPayer('private')}>Private</Chip>
      </div>
      <Async q={q}>{(o) => (
        <>
          {o.focus && (
            <div className="rounded-[10px] border border-line border-l-[3px] border-l-critical bg-white p-5">
              <div className="relative flex flex-wrap items-center gap-6">
                <div><div className="text-[12.5px] font-semibold uppercase tracking-wide text-text3">Biggest gap</div><div className="text-[18px] font-semibold">{o.focus.department}</div></div>
                <Big v={`${o.focus.rate}%`} l="came back" /><Big v={o.focus.came_back} l={`of ${o.focus.sent} files`} /><Big v={o.focus.amount_at_risk} l="at risk" />
                <div className="rounded-lg bg-mist px-4 py-2"><div className="text-[12px] text-text3">Main reason</div><div className="font-semibold">{o.focus.main_reason}</div></div>
              </div>
            </div>
          )}
          <div className="grid gap-4 lg:grid-cols-[1fr_1.4fr]">
            <Card className="p-5">
              <div className="mb-3 text-[15px] font-semibold">What happened to {o.sent} files</div>
              <Donut height={190} center={<div><div>{o.sent}</div><div className="font-body text-[11px] text-text3">files</div></div>}
                data={[{ name: 'Settled in full', value: o.split.settled, color: '#17A05D' }, { name: 'Deducted', value: o.split.deducted, color: '#D48806' }, { name: 'Rejected', value: o.split.rejected, color: '#D92D20' }]} />
              <div className="mt-4 grid grid-cols-3 gap-2 text-center text-[12px]">
                <Pill icon={CheckCircle2} c="#17A05D" v={o.split.settled} l="settled" /><Pill icon={Scissors} c="#D48806" v={o.split.deducted} l="deducted" /><Pill icon={Ban} c="#D92D20" v={o.split.rejected} l="rejected" />
              </div>
            </Card>
            <Card className="p-5">
              <div className="mb-3 text-[15px] font-semibold">Why they came back</div>
              <div className="space-y-3">
                {o.reasons.map((r) => {
                  const max = Math.max(...o.reasons.map((x) => x.count), 1)
                  const c = REASON_COLOR[r.code] ?? '#64748B'
                  return (
                    <div key={r.code} className="flex items-center gap-3">
                      <span className="w-[210px] text-[13.5px]">{r.label}</span>
                      <div className="flex h-5 flex-1 items-center gap-2"><div className="h-5 rounded" style={{ width: `${Math.max((r.count / max) * 100, 4)}%`, background: c }} /><span className="text-[12.5px] font-semibold tabular-nums">{r.count}</span></div>
                    </div>
                  )
                })}
              </div>
              <p className="mt-4 rounded-lg border border-line bg-subtle px-3 py-2 text-[13px] text-text2">→ Missing documents and mismatches are what the readiness check catches before sending.</p>
            </Card>
          </div>
          <Card className="p-5">
            <div className="mb-3 text-[15px] font-semibold">By department</div>
            <BarsChart data={o.departments.map((x) => ({ d: x.department, Settled: x.sent - x.came_back, 'Came back': x.came_back }))} x="d" stacked height={230}
              series={[{ key: 'Settled', label: 'Settled', color: '#34D399' }, { key: 'Came back', label: 'Came back', color: '#D92D20' }]} />
            <div className="mt-4 grid gap-2 md:grid-cols-2 xl:grid-cols-3">
              {o.departments.map((x) => (
                <div key={x.department} className="flex items-center gap-3 rounded-lg border border-line p-3">
                  <span className={clsx('inline-flex h-12 w-14 flex-col items-center justify-center rounded-lg border', rateTone(x.rate))}>
                    <span className="text-[15px] font-semibold leading-5">{x.rate}%</span><span className="text-[10px]">back</span></span>
                  <div className="min-w-0 flex-1"><div className="font-semibold">{x.department}</div><div className="truncate text-[12.5px] text-text2">{x.main_reason}</div></div>
                  <div className="text-right text-[12px] text-text3">{x.came_back}/{x.sent}<div>{x.amount_at_risk}</div></div>
                </div>
              ))}
            </div>
          </Card>
        </>
      )}</Async>
    </div>
  )
}

function Big({ v, l }: { v: React.ReactNode; l: string }) {
  return <div><div className="text-[22px] font-semibold leading-7 tabular-nums">{v}</div><div className="text-[12.5px] text-text3">{l}</div></div>
}
function Pill({ icon: Icon, c, v, l }: { icon: typeof Ban; c: string; v: number; l: string }) {
  return <div className="rounded-lg py-2" style={{ background: '#F9FAFB', border: '1px solid #E4E7EC' }}><Icon className="mx-auto size-4" style={{ color: c }} /><div className="text-[15px] font-semibold">{v}</div><div className="text-text2">{l}</div></div>
}
