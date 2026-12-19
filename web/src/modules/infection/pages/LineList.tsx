import { useMutation, useQuery } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, Download, ListFilter, Search } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Button, Card, Chip, DataTable, EmptyState, Input, PageTitle, SampleDataChip, Select, StatusChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDate } from '../../../lib/format'
import { flagMeta } from '../lib'

export function LineList() {
  const nav = useNavigate()
  const [f, setF] = useState({ ward: '', organism: '', sample: '', flag: '', search: '', page: 1 })
  const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== '' && v != null).map(([k, v]) => [k, String(v)])).toString()
  const q = useQuery({ queryKey: ['infection', 'line-list', qs], queryFn: () => api<any>(`/infection/line-list?${qs}`), placeholderData: (p) => p })
  const exp = useMutation({ mutationFn: () => post<any>('/infection/line-list/export') })
  const set = (k: string, v: string | number) => setF((s) => ({ ...s, [k]: v, page: k === 'page' ? Number(v) : 1 }))
  return (
    <div className="space-y-5">
      <PageTitle title="Line list" subtitle="Positive cultures, last 30 days" actions={<><SampleDataChip /><Button variant="secondary" icon={Download} loading={exp.isPending} onClick={() => exp.mutate()}>{exp.data ? 'Exported' : 'Export line list'}</Button></>} />
      <Async q={q}>{(d) => (
        <>
          <div className="flex flex-wrap gap-2">
            <Chip color="infection" icon={ListFilter} active={!f.flag} onClick={() => set('flag', '')}>All {Object.values(d.flag_counts as Record<string, number>).reduce((a, b) => a + b, 0)}</Chip>
            {Object.entries(flagMeta).map(([k, m]) => <Chip key={k} color="infection" active={f.flag === k} onClick={() => set('flag', k)}>{m.label} {d.flag_counts[k]}</Chip>)}
          </div>
          <Card className="p-4">
            <div className="mb-3 grid gap-2 md:grid-cols-[1.4fr_1fr_1fr_1fr]">
              <div className="relative"><Search className="absolute left-3 top-3 size-4 text-text3" /><Input className="pl-9" placeholder="Patient or lab number" value={f.search} onChange={(e) => set('search', e.target.value)} /></div>
              <Select value={f.ward} onChange={(e) => set('ward', e.target.value)}><option value="">All wards</option>{d.filters.wards.map((w: any) => <option key={w.id} value={w.id}>{w.name}</option>)}</Select>
              <Select value={f.organism} onChange={(e) => set('organism', e.target.value)}><option value="">All organisms</option>{d.filters.organisms.map((o: any) => <option key={o.id} value={o.id}>{o.name}</option>)}</Select>
              <Select value={f.sample} onChange={(e) => set('sample', e.target.value)}><option value="">All samples</option>{d.filters.samples.map((s: string) => <option key={s}>{s}</option>)}</Select>
            </div>
            <DataTable rows={d.rows} rowKey={(r: any) => r.id} onRowClick={(r: any) => r.flag === 'possible_cluster' ? nav('/infection') : r.flag === 'device_candidate' ? nav('/infection/devices') : undefined}
              empty={<EmptyState icon={Search} color="infection" title="No cultures match" hint="Change a filter or clear the search." />}
              columns={[
                { key: 'd', header: 'Collected', render: (r: any) => <span className="whitespace-nowrap">{fmtDate(r.collected_at)}</span> },
                { key: 'p', header: 'Patient', render: (r: any) => <div><div className="font-semibold">{r.patient}</div><div className="text-[12px] text-text3">{r.lab_no}</div></div> },
                { key: 'w', header: 'Ward · bed', render: (r: any) => <span>{r.ward} · <b>{r.bed}</b></span> },
                { key: 's', header: 'Sample', render: (r: any) => r.sample },
                { key: 'o', header: 'Organism', render: (r: any) => <i className="font-medium">{r.organism}</i> },
                { key: 'r', header: 'Pattern', render: (r: any) => <span className="text-[13px] text-text2">{r.resistance_pattern}</span>, className: 'max-w-[240px]' },
                { key: 'f', header: 'Flag', render: (r: any) => <StatusChip status={flagMeta[r.flag].status}>{flagMeta[r.flag].label}</StatusChip> },
              ]} />
            <div className="mt-3 flex items-center gap-2">
              <span className="text-[13px] text-text3">{d.total} cultures · page {d.page} of {d.pages}</span>
              <Button className="ml-auto" size="sm" variant="secondary" icon={ChevronLeft} disabled={d.page <= 1} onClick={() => set('page', d.page - 1)}>Previous</Button>
              <Button size="sm" variant="secondary" disabled={d.page >= d.pages} onClick={() => set('page', d.page + 1)}>Next<ChevronRight className="size-4" /></Button>
            </div>
          </Card>
        </>
      )}</Async>
    </div>
  )
}
