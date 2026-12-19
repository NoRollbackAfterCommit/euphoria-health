import { useQuery } from '@tanstack/react-query'
import { Activity as ActivityIcon, Clock, PauseCircle, PencilLine, Send, Timer } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { BarsChart, LineTrend } from '../../../components/charts'
import { Async, Button, Card, DataTable, ModuleHero, ProgressBar, Tabs } from '../../../components/ui'
import { api } from '../../../lib/api'

type A = {
  days: number; per_day: { day: string; sent: number; minutes: number; minutes_held: number }[]; sent: number; busiest: { day: string; sent: number } | null
  values_read: number; values_corrected: number; median_minutes: number; median_minutes_held: number
  corrections: { test: string; read: number; corrected: number; problem: string | null; source_label: string }[]
}

export function Activity() {
  const [days, setDays] = useState<'7' | '30'>('7')
  const q = useQuery({ queryKey: ['reports', 'activity', days], queryFn: () => api<A>(`/reports/activity/summary?days=${days}`) })
  return (
    <Async q={q}>{(a) => {
      const label = (d: string, i: number) => i === a.per_day.length - 1 ? 'Today' : new Date(d).toLocaleDateString('en-IN', days === '7' ? { weekday: 'short', day: 'numeric' } : { day: 'numeric', month: 'short' })
      const data = a.per_day.map((p, i) => ({ day: label(p.day, i), sent: p.sent, all: p.minutes || null, held: p.minutes_held || null }))
      const max = Math.max(1, ...a.corrections.map((c) => c.corrected))
      return (
        <div className="space-y-5">
          <ModuleHero module="reports" icon={ActivityIcon} title="Lab activity" subtitle={`Meghna Diagnostics · last ${a.days} days`}
            actions={<><Tabs value={days} onChange={setDays} items={[{ value: '7', label: '7 days' }, { value: '30', label: '30 days' }]} /></>}
            stats={[{ label: 'reports sent', value: a.sent, icon: Send }, { label: 'min to send', value: a.median_minutes, icon: Timer },
              { label: 'min with a hold', value: a.median_minutes_held, icon: PauseCircle }, { label: 'values corrected', value: a.values_corrected, icon: PencilLine }]} />
          <div className="grid gap-5 lg:grid-cols-2">
            <Card className="p-4">
              <div className="mb-2 flex items-center gap-2"><Send className="size-4 text-[#8B5CF6]" /><b className="flex-1">Reports sent per day</b>
                {a.busiest && <span className="text-[12.5px] text-text3">Busiest: {new Date(a.busiest.day).toLocaleDateString('en-IN', { weekday: 'long' })}</span>}</div>
              <BarsChart data={data} x="day" series={[{ key: 'sent', label: 'Sent', color: '#8B5CF6' }]} height={240} />
              <div className="text-[12px] text-text3">Today so far</div>
            </Card>
            <Card className="p-4">
              <div className="mb-2 flex items-center gap-2"><Clock className="size-4 text-[#EC4899]" /><b>Minutes from arrival to sent (median)</b></div>
              <LineTrend data={data} x="day" unit=" m" series={[{ key: 'all', label: 'All reports', color: '#8B5CF6' }, { key: 'held', label: 'With a critical hold', color: '#F43F5E' }]} height={240} />
            </Card>
          </div>
          <Card className="p-4">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <PencilLine className="size-4 text-[#F59E0B]" /><b className="flex-1">Values corrected by staff · {a.values_corrected} of {a.values_read.toLocaleString('en-IN')}</b>
              <Link to="/reports"><Button size="sm" variant="secondary">Open the check screen</Button></Link>
            </div>
            <DataTable rows={a.corrections} rowKey={(c) => c.test} columns={[
              { key: 't', header: 'Test', render: (c) => <b>{c.test}</b> },
              { key: 'r', header: 'Read', render: (c) => c.read },
              { key: 'c', header: 'Corrected', render: (c) => <div className="flex w-40 items-center gap-2"><ProgressBar value={c.corrected} max={max} color="#F59E0B" /><b>{c.corrected}</b></div> },
              { key: 'p', header: 'Most common problem', render: (c) => <span className="text-[13px] text-text2">{c.problem ?? '—'}</span> },
              { key: 's', header: 'Mostly from', render: (c) => <span className="rounded-full bg-[#F1EAFF] px-2.5 py-1 text-[12.5px] font-semibold text-[#6d28d9]">{c.source_label}</span> },
            ]} />
            <p className="mt-2 text-[12.5px] text-text3">Every correction is in the audit log with the person's name.</p>
          </Card>
        </div>
      )
    }}</Async>
  )
}
