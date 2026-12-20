import { useQuery } from '@tanstack/react-query'
import { Ban, BarChart3, CheckCircle2, Clock, Download, Ear, Flag, Mic, TrendingUp } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { TrendChart } from '../../../components/charts'
import { Async, Button, Card, LocalAIBadge, ModuleHero, Panel, ProgressBar, Select, StatTile, StatusChip, clsx } from '../../../components/ui'
import { api } from '../../../lib/api'
import { fmtDate } from '../../../lib/format'
import { downloadFile } from '../lib'

type Q = { doctors: { id: string; full_name: string }[]; weeks: { week: string; pct_all: number; pct_medicines: number | null }[]
  sections: { section: string; drafted: number; accepted: number; accepted_pct: number; corrected_pct: number; common: string; flag: boolean }[]
  use: { consultations: number; signed: number; unsigned_day: number; declined: number }; latest_pct: number | null; first_pct: number | null; waiting_names: number }

const SEC_HEX: Record<string, string> = { complaints: '#108A80', history: '#3A7CC0', examination: '#7A5AC8', assessment: '#B5527A', plan: '#D48806', medicines: '#17A05D' }

export function Quality() {
  const [doc, setDoc] = useState('')
  const q = useQuery({ queryKey: ['scribe', 'quality', doc], queryFn: () => api<Q>(`/scribe/quality${doc ? `?doctor_id=${doc}` : ''}`) })
  const d = q.data
  return (
    <div className="space-y-5">
      <ModuleHero module="scribe" icon={BarChart3} title="Use and quality" subtitle="How much of each draft doctors keep as written"
        stats={[{ label: 'Kept as drafted', value: d?.latest_pct != null ? `${d.latest_pct}%` : '…', icon: CheckCircle2 },
          { label: '8 weeks ago', value: d?.first_pct != null ? `${d.first_pct}%` : '…', icon: TrendingUp }]}
        actions={<div className="flex items-center gap-2">
          <Select value={doc} onChange={(e) => setDoc(e.target.value)} className="!w-52 !bg-white" style={{ color: '#0E1633' }}>
            <option value="">All doctors</option>{d?.doctors.map((x) => <option key={x.id} value={x.id}>{x.full_name}</option>)}
          </Select>
          <Button variant="secondary" icon={Download} onClick={() => downloadFile(`/scribe/quality.csv${doc ? `?doctor_id=${doc}` : ''}`, 'scribe-quality.csv')}>Spreadsheet</Button>
        </div>} />
      <Async q={q}>{(d) => (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile color="scribe" icon={Mic} label="Consultations · 4 weeks" value={d.use.consultations} />
            <StatTile color="scribe" icon={CheckCircle2} label="Signed" value={d.use.signed} sub={d.use.consultations ? `${Math.round(100 * d.use.signed / d.use.consultations)}%` : undefined} />
            <StatTile color="scribe" icon={Clock} label="Unsigned over a day" value={d.use.unsigned_day} />
            <StatTile color="scribe" icon={Ban} label="Patient said no" value={d.use.declined} />
          </div>
          <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
            <Panel title="Kept as drafted, by week" color="scribe" icon={TrendingUp} action={<LocalAIBadge />}>
              <TrendChart data={d.weeks.map((w) => ({ ...w, label: fmtDate(w.week).replace(/ \d{4}$/, '') }))} x="label" unit="%" height={500}
                series={[{ key: 'pct_all', label: 'All note lines', color: '#108A80' }, { key: 'pct_medicines', label: 'Medicine names', color: '#B5527A' }]} />
            </Panel>
            <Panel title="By section · 4 weeks" color="scribe" icon={BarChart3}>
              <div className="space-y-3">
                {d.sections.map((s) => (
                  <div key={s.section} className={clsx('rounded-lg p-2.5', s.flag && 'bg-watch-bg ring-1 ring-watch/40')}>
                    <div className="mb-1 flex items-center gap-2 text-[14px]">
                      <span className="size-2.5 rounded-full" style={{ background: SEC_HEX[s.section] }} />
                      <span className="flex-1 font-semibold capitalize">{s.section}</span>
                      {s.flag && <StatusChip status="watch" icon={Flag}>Most corrected</StatusChip>}
                      <span className="w-12 text-right font-semibold tabular-nums">{s.accepted_pct}%</span>
                    </div>
                    <ProgressBar value={s.accepted_pct} color={SEC_HEX[s.section]} />
                    <div className="mt-1 text-[12.5px] text-text3">{s.drafted} lines · often changed: {s.common}</div>
                  </div>
                ))}
              </div>
            </Panel>
          </div>
          {d.waiting_names > 0 && (
            <Card className="flex items-center gap-3 p-4">
              <span className="inline-flex size-10 items-center justify-center rounded-lg bg-watch-bg text-watch"><Ear className="size-[18px]" /></span>
              <div className="flex-1"><b>{d.waiting_names} spoken medicine names</b> are not on the formulary yet</div>
              <Link to="/scribe/formulary"><Button variant="secondary">Open formulary</Button></Link>
            </Card>
          )}
        </>
      )}</Async>
    </div>
  )
}
