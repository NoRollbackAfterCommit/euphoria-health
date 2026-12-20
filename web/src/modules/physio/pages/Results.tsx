import { useQuery } from '@tanstack/react-query'
import { BookOpen, CalendarCheck, Download, ListTodo, TrendingUp } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BarsChart } from '../../../components/charts'
import { Async, Button, Card, DataTable, PageTitle, Panel, ProgressBar, SampleDataChip, Select, StatTile, StatusChip } from '../../../components/ui'
import { api } from '../../../lib/api'
import type { Results as ResultsData } from '../types'

export function Results() {
  const nav = useNavigate()
  const [weeks, setWeeks] = useState('8')
  const q = useQuery({ queryKey: ['physio', 'results', weeks], queryFn: () => api<ResultsData>(`/physio/results?weeks=${weeks}`) })
  return (
    <div className="space-y-5">
      <PageTitle title="Clinic results" subtitle="Sessions done and range gained"
        actions={<><SampleDataChip /><Select className="max-w-[150px]" value={weeks} onChange={(e) => setWeeks(e.target.value)}><option value="4">4 weeks</option><option value="8">8 weeks</option><option value="12">12 weeks</option></Select>
          <Button variant="secondary" icon={Download}>Download table</Button></>} />
      <Async q={q}>{(d) => (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <StatTile icon={CalendarCheck} color="physio" label="Sessions done of planned" value={`${d.adherence ?? '—'}%`} trend={d.weekly.map((w) => w.done)} />
            <StatTile icon={TrendingUp} color="scribe" label="Average range gained" value={`${d.avg_change > 0 ? '+' : ''}${d.avg_change}°`} />
            <StatTile icon={ListTodo} color="claims" label="Open tasks" value={d.open_tasks ?? 0} onClick={() => nav('/physio/tasks')} />
          </div>
          <Panel title="Sessions each week" icon={CalendarCheck} color="physio" action={d.weekly.some((w) => w.in_progress) && <StatusChip status="info">This week still in progress</StatusChip>}>
            <BarsChart data={d.weekly.map((w) => ({ week: w.week + (w.in_progress ? ' •' : ''), Planned: w.planned, Done: w.done }))} x="week"
              series={[{ key: 'Planned', label: 'Planned', color: '#D0D5DD' }, { key: 'Done', label: 'Done', color: '#17A05D' }]} height={260} />
          </Panel>
          <Card className="p-4">
            <h2 className="mb-3 text-[18px]">Change in range by programme</h2>
            <DataTable rows={d.by_programme} rowKey={(r) => r.patient + r.condition} columns={[
              { key: 'c', header: 'Programme', render: (r) => <div><div className="font-semibold">{r.condition}</div><div className="text-[12.5px] text-text3">{r.patient}</div></div> },
              { key: 's', header: 'Stage', render: (r) => <StatusChip status="info">{r.stage}</StatusChip> },
              { key: 'a', header: 'Start → now', render: (r) => r.first_angle != null ? <span className="font-semibold">{Math.round(r.first_angle)}° → {Math.round(r.last_angle!)}°</span> : '—' },
              { key: 'ch', header: 'Change', render: (r) => r.change == null ? <StatusChip status="neutral">No sessions</StatusChip> : <b style={{ color: r.change >= 0 ? '#067647' : '#B42318' }}>{r.change > 0 ? '+' : ''}{r.change}°</b> },
              { key: 'ad', header: 'Sessions done', render: (r) => r.adherence == null ? '—' : <div className="flex w-40 items-center gap-2"><ProgressBar value={r.adherence} color={r.adherence >= 75 ? '#17A05D' : '#D48806'} /><span className="text-[13px]">{r.adherence}%</span></div> },
              { key: 'p', header: 'Average pain', render: (r) => r.avg_pain ?? '—' },
            ]} />
          </Card>
          <div className="flex justify-end"><Button variant="ghost" icon={BookOpen} onClick={() => nav('/physio/exercises')}>Open the exercise library</Button></div>
        </>
      )}</Async>
    </div>
  )
}
