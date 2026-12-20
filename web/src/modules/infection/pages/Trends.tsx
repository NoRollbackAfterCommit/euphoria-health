import { useMutation, useQuery } from '@tanstack/react-query'
import { FilePlus2, TrendingUp } from 'lucide-react'
import { useState } from 'react'
import { LineTrend } from '../../../components/charts'
import { Async, Button, Card, DataTable, PageTitle, Panel, SampleDataChip, Select, StatTile, StatusChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import type { Trends as TrendsData } from '../types'

export function Trends() {
  const [org, setOrg] = useState('')
  const [ab, setAb] = useState('')
  const qs = new URLSearchParams({ ...(org && { organism: org }), ...(ab && { antibiotic: ab }) }).toString()
  const q = useQuery({ queryKey: ['infection', 'trends', qs], queryFn: () => api<TrendsData>(`/infection/trends?${qs}`), placeholderData: (p) => p })
  const add = useMutation({ mutationFn: () => post('/infection/trends/add-to-report') })
  return (
    <div className="space-y-5">
      <PageTitle title="Resistance trends" subtitle="Percent resistant by month" actions={<><SampleDataChip /><Button icon={FilePlus2} loading={add.isPending} onClick={() => add.mutate()}>{add.isSuccess ? 'Added to report' : 'Add to committee report'}</Button></>} />
      <Async q={q}>{(d) => {
        const valid = d.months.filter((m) => m.pct != null && !m.too_few)
        const last = valid[valid.length - 1], firstM = valid[0]
        return (
          <>
            <Card className="flex flex-wrap gap-3 p-4">
              <Select className="max-w-[260px]" value={org || d.organism_id} onChange={(e) => setOrg(e.target.value)}>{d.organisms.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</Select>
              <Select className="max-w-[240px]" value={ab || d.antibiotic_id} onChange={(e) => setAb(e.target.value)}>{d.antibiotics.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</Select>
              <StatusChip status="info">12 months</StatusChip>
            </Card>
            <div className="grid gap-4 md:grid-cols-3">
              <StatTile icon={TrendingUp} color="infection" label="Latest month resistant" value={last ? `${last.pct}%` : '—'} trend={valid.map((m) => m.pct ?? 0)} />
              <StatTile icon={TrendingUp} color="claims" label="12 months ago" value={firstM ? `${firstM.pct}%` : '—'} />
              <StatTile icon={TrendingUp} color="eldercare" label="Isolates tested" value={d.months.reduce((a: number, m) => a + m.tested, 0)} />
            </div>
            <Panel title={<span><i>{d.organism}</i> · {d.antibiotic}</span>} icon={TrendingUp} color="infection">
              <LineTrend data={d.months.map((m) => ({ month: m.label, resistant: m.too_few ? null : m.pct }))} x="month" series={[{ key: 'resistant', label: '% resistant', color: '#D92D20' }]} unit="%" height={280} />
              <p className="text-[12.5px] text-text3">A month with too few isolates is left out and marked “Too few to judge”.</p>
            </Panel>
            <Card className="p-4">
              <DataTable rows={d.months} rowKey={(r) => r.month} columns={[
                { key: 'm', header: 'Month', render: (r) => new Date(r.month).toLocaleDateString('en-IN', { month: 'short', year: 'numeric' }) },
                { key: 't', header: 'Tested', render: (r) => r.tested },
                { key: 'r', header: 'Resistant', render: (r) => r.resistant },
                { key: 'p', header: '% resistant', render: (r) => r.too_few ? <StatusChip status="neutral">Too few to judge</StatusChip> : <b style={{ color: r.pct >= 50 ? '#B42318' : r.pct >= 25 ? '#A14A07' : '#067647' }}>{r.pct}%</b> },
              ]} />
            </Card>
          </>
        )
      }}</Async>
    </div>
  )
}
