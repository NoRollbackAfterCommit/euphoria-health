import { useQuery } from '@tanstack/react-query'
import { BarChart3, CalendarX, Download, PhoneCall, Siren, Smile, Users } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BarsChart } from '../../../components/charts'
import { Async, Avatar, Button, Chip, DataTable, PageTitle, Panel, StatTile, StatusChip } from '../../../components/ui'
import { api, tokenStore } from '../../../lib/api'
import { fmtDate } from '../../../lib/format'
import { type Patient } from '../lib'

type Res = {
  days: number; lowest_reach: string | null
  reach_by_condition: { condition: string; patients: number; calls: number; reached: number; pct: number }[]
  red_flags_by_condition: { condition: string; red_flags: number; admitted: number; open: number }[]
  missed_visits: { id: string; due_on: string; condition: string; department: string; enrolment_id: string; calls_reached: number; patient: Patient }[]
  totals: { patients: number; reached_pct: number; red_flags: number; missed_visits: number; satisfaction: number | null }
}

async function download(days: number) {
  const r = await fetch(`/api/aftercare/results.csv?days=${days}`, { headers: { Authorization: `Bearer ${tokenStore.get()}` } })
  const url = URL.createObjectURL(await r.blob())
  Object.assign(document.createElement('a'), { href: url, download: `aftercare-results-${days}d.csv` }).click()
}

export function Results() {
  const nav = useNavigate()
  const [days, setDays] = useState(30)
  const q = useQuery({ queryKey: ['aftercare', 'results', days], queryFn: () => api<Res>(`/aftercare/results?days=${days}`) })
  return (
    <div className="space-y-5">
      <PageTitle title="Aftercare results" subtitle="Who we reached, what we caught, who missed their visit"
        actions={<>
          {[7, 30, 90].map((d) => <Chip key={d} color="aftercare" active={days === d} onClick={() => setDays(d)}>{d} days</Chip>)}
          <Button variant="secondary" icon={Download} onClick={() => download(days)}>Spreadsheet</Button>
        </>} />
      <Async q={q}>{(d) => (
        <>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            <StatTile icon={Users} color="aftercare" label="Patients called" value={d.totals.patients} />
            <StatTile icon={PhoneCall} color="eldercare" label="Patients reached" value={`${d.totals.reached_pct}%`} />
            <StatTile icon={Siren} color="infection" label="Red flags caught" value={d.totals.red_flags} />
            <StatTile icon={Smile} color="physio" label="Satisfaction / 5" value={d.totals.satisfaction ?? '—'} />
          </div>
          <div className="grid gap-5 xl:grid-cols-2">
            <Panel title="Reached, by condition" color="aftercare" icon={BarChart3}
              action={d.lowest_reach && <StatusChip status="critical">Lowest: {d.lowest_reach}</StatusChip>}>
              <BarsChart layout="vertical" height={300} unit="%" x="condition" colorByIndex
                data={d.reach_by_condition.map((r) => ({ ...r, condition: r.condition === d.lowest_reach ? `▼ ${r.condition}` : r.condition }))}
                series={[{ key: 'pct', label: 'Calls reached %' }]} />
            </Panel>
            <Panel title="Red flags, by condition" color="aftercare" icon={Siren}>
              <BarsChart height={300} x="condition" stacked
                data={d.red_flags_by_condition.map((r) => ({ condition: r.condition.replace(/ (surgery|delivery|replacement)$/, '').replace('Any other discharge', 'Other'), admitted: r.admitted, other: r.red_flags - r.admitted }))}
                series={[{ key: 'admitted', label: 'Admitted', color: '#D92D20' }, { key: 'other', label: 'Advised or booked', color: '#E9B9CC' }]} />
            </Panel>
          </div>
          <Panel title={`Missed follow-up visits · ${d.missed_visits.length}`} color="aftercare" icon={CalendarX}>
            <DataTable rowKey={(r) => r.id} rows={d.missed_visits} onRowClick={(r) => nav(`/aftercare/patient/${r.enrolment_id}`)} columns={[
              { key: 'p', header: 'Patient', render: (r) => <div className="flex items-center gap-2"><Avatar name={r.patient.name} size={28} /><b>{r.patient.name}</b></div> },
              { key: 'c', header: 'Condition', render: (r) => r.condition },
              { key: 'd', header: 'Department', render: (r) => r.department },
              { key: 'due', header: 'Was due', render: (r) => <StatusChip status="critical" icon={CalendarX}>{fmtDate(r.due_on)}</StatusChip> },
              { key: 'r', header: 'Calls reached', render: (r) => <span className="font-semibold">{r.calls_reached} / 3</span> },
            ]} />
          </Panel>
        </>
      )}</Async>
    </div>
  )
}
