import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, AlertTriangle, BedDouble, CalendarRange, FileText, GraduationCap, Pill, Send, Siren } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { ApprovalBar, Async, Card, Chip, Panel, StatTile } from '../../../components/ui'
import { TrendChart } from '../../../components/charts'
import { api, post } from '../../../lib/api'
import { IfCan, useAuth } from '../../../lib/auth'
import { fmtDateTime, fmtDay } from '../../../lib/format'
import { HomeHeader } from '../lib'
import type { Monthly as MonthlyData } from '../types'

function months() {
  const out: { v: string; l: string }[] = []
  const d = new Date()
  for (let i = 1; i <= 3; i++) {
    const m = new Date(d.getFullYear(), d.getMonth() - i, 1)
    out.push({ v: `${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, '0')}`, l: m.toLocaleDateString('en-IN', { month: 'long' }) })
  }
  return out
}

export function Monthly() {
  const { hid } = useParams()
  const { me } = useAuth()
  const qc = useQueryClient()
  const ms = months()
  const [month, setMonth] = useState(ms[0].v)
  const key = ['eldercare', 'monthly', hid, month]
  const q = useQuery({ queryKey: key, queryFn: () => api<MonthlyData>(`/eldercare/homes/${hid}/monthly?month=${month}`) })
  const send = useMutation({ mutationFn: () => post<MonthlyData>(`/eldercare/homes/${hid}/monthly/approve`, { month }), onSuccess: (d) => qc.setQueryData(key, d) })
  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => (
        <>
          <HomeHeader home={d.home} />
          <div className="flex flex-wrap gap-2">{ms.map((m) => <Chip key={m.v} color="eldercare" icon={CalendarRange} active={month === m.v} onClick={() => setMonth(m.v)}>{m.l}</Chip>)}</div>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile icon={BedDouble} color="eldercare" label="Average sleep" value={d.sleep_avg != null ? `${d.sleep_avg} h` : '—'} />
            <StatTile icon={Pill} color="physio" label="Medicines taken" value={d.taken} />
            <StatTile icon={AlertTriangle} color="claims" label="Medicines missed" value={d.missed} />
            <StatTile icon={Siren} color="infection" label="Alerts" value={d.alerts} />
          </div>
          <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
            <Panel title="Sleep each night" icon={BedDouble} color="eldercare">
              {d.days.length ? <TrendChart data={d.days.map((x) => ({ day: Number(x.day.slice(8, 10)), sleep: Number(x.sleep_hours) }))} x="day" unit=" h" series={[{ key: 'sleep', label: 'Sleep', color: '#8B5CF6' }]} height={230} />
                : <div className="py-10 text-center text-text3">No data for this month</div>}
            </Panel>
            <Panel title="Week by week" icon={Activity} color="eldercare">
              <table className="w-full text-[13.5px]">
                <thead><tr className="text-left text-[12px] text-text3"><th className="pb-2">Week of</th><th className="pb-2">Sleep</th><th className="pb-2">Active</th><th className="pb-2">Missed</th><th className="pb-2">Alerts</th></tr></thead>
                <tbody>
                  {d.weeks.map((w) => (
                    <tr key={w.week_start} className="border-t border-line">
                      <td className="py-2 font-medium">{fmtDay(w.week_start)}{w.learning && <GraduationCap className="ml-1 inline size-3.5 text-[#0EA5E9]" />}</td>
                      <td>{w.sleep} h</td><td>{Math.round(w.active / 6) / 10} h</td>
                      <td><span className={w.missed ? 'font-semibold text-watch' : ''}>{w.missed}</span></td>
                      <td><span className={w.alerts ? 'font-semibold text-critical' : ''}>{w.alerts}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Panel>
          </div>
          {d.draft && (
            <Panel title="Summary for the family" icon={FileText} color="eldercare" action={<span className="inline-flex items-center gap-1 rounded-full bg-watch-bg px-2.5 py-1 text-[12.5px] font-semibold text-watch"><AlertTriangle className="size-3.5" />Check this</span>}>
              <div className="grid gap-4 md:grid-cols-2">
                <Card className="bg-mist p-4 text-[15px] leading-7"><Highlight text={d.draft} marks={d.check_this} /></Card>
                <Card className="bg-[#F0F9FF] p-4 text-[15px] leading-7" lang="bn"><div className="mb-1 text-[12px] font-semibold text-[#0369A1]">বাংলা · sent to family</div>{d.draft_bn}</Card>
              </div>
            </Panel>
          )}
          {d.draft && (d.status === 'sent' && d.approval
            ? <ApprovalBar who="" role="" primary="" onPrimary={() => {}} done={{ by: d.approval.by, at: fmtDateTime(d.approval.decided_at) }} />
            : <IfCan module="eldercare" waitingFor="the care agency coordinator"><ApprovalBar who={me?.full_name ?? ''} role="Care agency coordinator" primary="Approve and send to family" primaryIcon={Send} loading={send.isPending} onPrimary={() => send.mutate()} /></IfCan>)}
        </>
      )}</Async>
    </div>
  )
}

function Highlight({ text, marks }: { text: string; marks: string[] }) {
  const m = marks.find((x) => text.includes(x))
  if (!m) return <>{text}</>
  const [a, b] = text.split(m)
  return <>{a}<mark className="rounded bg-[#FEF3C7] px-1 text-midnight underline decoration-[#F59E0B] decoration-2 underline-offset-4">{m}</mark>{b}</>
}
