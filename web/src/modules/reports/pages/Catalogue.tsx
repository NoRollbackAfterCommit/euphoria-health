import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, ChevronLeft, ChevronRight, CircleSlash, Hourglass, Languages, PenLine, Plus, Search, ShieldAlert, ShieldCheck, TestTubes } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Button, Card, Chip, DataTable, EmptyState, Field, IconButton, Input, Modal, ModuleHero, StatusChip, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { chartPalette } from '../../theme'

type Test = {
  id: string; code: string; name: string; group: string; unit: string; range: string; critical: string | null
  wording: { state: 'approved' | 'waiting' | 'missing' | 'none'; label: string; languages: string[]; missing?: string[]; version: number | null; draft?: boolean }
}
type F = 'all' | 'approved' | 'waiting' | 'missing' | 'none'
const PER = 10

export function Catalogue() {
  const q = useQuery({ queryKey: ['reports', 'catalogue'], queryFn: () => api<Test[]>('/reports/catalogue/tests') })
  const [f, setF] = useState<F>('all')
  const [term, setTerm] = useState('')
  const [page, setPage] = useState(0)
  const [adding, setAdding] = useState(false)
  const nav = useNavigate()
  const groups = [...new Set(q.data?.map((t) => t.group) ?? [])]
  const count = (s: F) => q.data?.filter((t) => s === 'all' || t.wording.state === s).length ?? 0

  return (
    <div className="space-y-5">
      <ModuleHero module="reports" icon={TestTubes} title="Test catalogue" subtitle="Lab ranges, critical limits and patient wording"
        actions={<><Button variant="secondary" icon={Plus} onClick={() => setAdding(true)}>Add a test</Button></>}
        stats={[{ label: 'tests', value: count('all'), icon: TestTubes }, { label: 'approved', value: count('approved'), icon: ShieldCheck },
          { label: 'waiting', value: count('waiting'), icon: Hourglass }, { label: 'need wording', value: count('none') + count('missing'), icon: PenLine }]} />
      <div className="flex flex-wrap items-center gap-2">
        {([['all', 'All', BookOpen], ['approved', 'Approved', ShieldCheck], ['waiting', 'Waiting', Hourglass], ['missing', 'Language missing', Languages], ['none', 'No wording', CircleSlash]] as const)
          .map(([k, l, I]) => <Chip key={k} color="reports" icon={I} active={f === k} onClick={() => { setF(k); setPage(0) }}>{l} <span className="opacity-70">{count(k)}</span></Chip>)}
        <div className="relative ml-auto w-64">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-text3" />
          <Input className="h-9 pl-9" placeholder="Find a test" value={term} onChange={(e) => { setTerm(e.target.value); setPage(0) }} />
        </div>
      </div>
      <Async q={q}>{(all) => {
        const rows = all.filter((t) => (f === 'all' || t.wording.state === f) && (!term || t.name.toLowerCase().includes(term.toLowerCase())))
        const pages = Math.max(1, Math.ceil(rows.length / PER))
        return (
          <Card className="p-2">
            <DataTable rows={rows.slice(page * PER, page * PER + PER)} rowKey={(t) => t.id} onRowClick={(t) => nav(`/reports/tests/${t.id}/wording`)}
              empty={<EmptyState icon={Search} color="reports" title="No test found" />}
              columns={[
                { key: 'name', header: 'Test', render: (t) => (
                  <div className="flex items-center gap-3">
                    <span className="inline-flex size-9 items-center justify-center rounded-lg text-[12px] font-semibold text-white" style={{ background: chartPalette[groups.indexOf(t.group) % chartPalette.length] }}>{t.code.slice(0, 3)}</span>
                    <div className="leading-tight"><div className="font-semibold">{t.name}</div><div className="text-[12.5px] text-text3">{t.group}</div></div>
                  </div>) },
                { key: 'unit', header: 'Unit', render: (t) => <span className="rounded-md bg-mist px-2 py-0.5 text-[13px] font-medium">{t.unit}</span> },
                { key: 'range', header: 'Lab range', render: (t) => <span className="text-[13px] text-text2">{t.range}</span> },
                { key: 'crit', header: 'Held when', render: (t) => t.critical ? <StatusChip status="critical" icon={ShieldAlert}>{t.critical}</StatusChip> : <StatusChip status="neutral" icon={CircleSlash}>None set</StatusChip> },
                { key: 'w', header: 'Patient wording', render: (t) => <Wording t={t} /> },
                { key: 'v', header: 'Version', render: (t) => <span className="text-[13px] text-text2">{t.wording.version ? `v${t.wording.version}${t.wording.draft ? ' + draft' : ''}` : '—'}</span> },
                { key: 'a', header: '', className: 'text-right', render: (t) => <Button size="sm" variant={t.wording.state === 'none' ? 'primary' : 'secondary'} icon={PenLine}>{t.wording.state === 'none' ? 'Write' : 'Open'}</Button> },
              ]} />
            <div className="flex items-center justify-end gap-2 px-3 py-2 text-[13px] text-text3">
              {rows.length} tests · page {page + 1} of {pages}
              <IconButton icon={ChevronLeft} label="Previous" disabled={page === 0} onClick={() => setPage(page - 1)} />
              <IconButton icon={ChevronRight} label="Next" disabled={page >= pages - 1} onClick={() => setPage(page + 1)} />
            </div>
          </Card>
        )
      }}</Async>
      <AddTest open={adding} onClose={() => setAdding(false)} />
    </div>
  )
}

function Wording({ t }: { t: Test }) {
  const st = { approved: 'good', waiting: 'watch', missing: 'watch', none: 'critical' } as const
  return (
    <div className="flex items-center gap-2">
      <StatusChip status={st[t.wording.state]}>{t.wording.state === 'approved' ? 'Approved' : t.wording.state === 'waiting' ? 'Waiting' : t.wording.state === 'missing' ? 'Language missing' : 'No wording'}</StatusChip>
      <span className="flex gap-0.5">
        {['en', 'bn', 'hi'].map((l) => (
          <span key={l} className={clsx('inline-flex h-5 w-6 items-center justify-center rounded text-[10.5px] font-semibold uppercase',
            t.wording.languages.includes(l) ? 'border-[#b8c3fb] bg-cobalt-tint text-cobalt-text' : 'bg-line text-text3 line-through')}>{l}</span>
        ))}
      </span>
    </div>
  )
}

function AddTest({ open, onClose }: { open: boolean; onClose: () => void }) {
  const qc = useQueryClient()
  const [v, setV] = useState({ code: '', name: '', unit: '', group: '' })
  const m = useMutation({ mutationFn: () => post('/reports/catalogue/tests', v), onSuccess: () => { qc.invalidateQueries({ queryKey: ['reports', 'catalogue'] }); onClose() } })
  return (
    <Modal open={open} onClose={onClose} title="Add a test" footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button icon={Plus} disabled={!v.code || !v.name} loading={m.isPending} onClick={() => m.mutate()}>Add test</Button></>}>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Code"><Input value={v.code} onChange={(e) => setV({ ...v, code: e.target.value })} placeholder="B12" /></Field>
        <Field label="Unit"><Input value={v.unit} onChange={(e) => setV({ ...v, unit: e.target.value })} placeholder="pg/mL" /></Field>
        <div className="col-span-2"><Field label="Name"><Input value={v.name} onChange={(e) => setV({ ...v, name: e.target.value })} /></Field></div>
        <div className="col-span-2"><Field label="Group"><Input value={v.group} onChange={(e) => setV({ ...v, group: e.target.value })} placeholder="Vitamins" /></Field></div>
      </div>
      {m.error && <p className="mt-2 text-[13px] text-critical">{m.error.message}</p>}
    </Modal>
  )
}
