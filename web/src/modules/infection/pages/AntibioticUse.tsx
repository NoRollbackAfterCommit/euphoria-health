import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, ArrowUpRight, CheckCircle2, Download, Pill } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { BarsChart } from '../../../components/charts'
import { Async, Button, Card, PageTitle, Panel, SampleDataChip, Select, Sparkline, StatusChip } from '../../../components/ui'
import { api } from '../../../lib/api'
import type { AntibioticUse as AntibioticUseData } from '../types'

export function AntibioticUse() {
  const [ab, setAb] = useState('')
  const q = useQuery({ queryKey: ['infection', 'use', ab], queryFn: () => api<AntibioticUseData>(`/infection/antibiotic-use${ab ? `?antibiotic=${ab}` : ''}`), placeholderData: (p) => p })
  return (
    <div className="space-y-5">
      <PageTitle title="Antibiotic use by ward" subtitle="Defined daily doses per 1,000 patient-days, against each ward's six-month average" actions={<><SampleDataChip /><Button variant="secondary" icon={Download}>Export table</Button></>} />
      <Async q={q}>{(d) => (
        <>
          {d.pharmacy_late && (
            <Card className="flex flex-wrap items-center gap-3 border-watch/40 bg-watch-bg px-5 py-3.5">
              <AlertTriangle className="size-5 text-watch" /><div className="flex-1 text-[14px]"><b>Pharmacy data is one day behind.</b> Last night's import failed.</div>
              <Link to="/infection/connections" className="text-[14px] font-semibold text-cobalt-text hover:underline">See what to do</Link>
            </Card>
          )}
          <Card className="flex flex-wrap items-center gap-3 p-4">
            <Pill className="size-5 text-infection-500" />
            <Select className="max-w-[260px]" value={ab || d.antibiotic.id} onChange={(e) => setAb(e.target.value)}>{d.antibiotics.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</Select>
            <StatusChip status="info">This month vs six-month average</StatusChip>
            <span className="ml-auto text-[13px] text-text3">DDD = {d.antibiotic.ddd_grams} g</span>
          </Card>
          <Panel title="Wards" icon={Pill} color="infection">
            <BarsChart data={d.wards.map((w) => ({ ward: w.code, 'This month': w.ddd_per_1000, Average: w.baseline }))} x="ward"
              series={[{ key: 'This month', label: 'This month', color: '#D92D20' }, { key: 'Average', label: 'Six-month average', color: '#D0D5DD' }]} height={260} />
          </Panel>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {d.wards.map((w) => {
              const above = w.state === 'above'
              const pct = w.baseline ? Math.round(((w.ddd_per_1000 ?? 0) / w.baseline - 1) * 100) : 0
              return (
                <Card key={w.ward_id} className="p-4" style={{ borderColor: above ? '#D92D20' : undefined }}>
                  <div className="flex items-center gap-2"><div className="font-semibold text-[16px] flex-1 truncate">{w.ward}</div>
                    {above ? <StatusChip status="critical" icon={ArrowUpRight}>Above baseline</StatusChip> : <StatusChip status="good" icon={CheckCircle2}>Within baseline</StatusChip>}</div>
                  <div className="mt-2 flex items-end gap-3">
                    <div><span className="text-[24px] font-semibold leading-8 tabular-nums">{w.ddd_per_1000 ?? '—'}</span><span className="ml-1 text-[12px] text-text3">DDD/1,000</span>
                      <div className="text-[12.5px] text-text3">Average {w.baseline ?? '—'} · <b style={{ color: above ? '#B42318' : '#067647' }}>{pct > 0 ? '+' : ''}{pct}%</b></div></div>
                    <div className="ml-auto"><Sparkline data={w.history.map((h) => h.value)} color={above ? '#D92D20' : '#17A05D'} width={110} height={40} /></div>
                  </div>
                </Card>
              )
            })}
          </div>
        </>
      )}</Async>
    </div>
  )
}
