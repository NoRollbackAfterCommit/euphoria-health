import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ban, BookPlus, Ear, Link2, Pill, Plus, Search, Upload } from 'lucide-react'
import { useState } from 'react'
import { Async, Avatar, Button, Card, Chip, DataTable, EmptyState, Field, Input, Modal, ModuleHero, Panel, Select, StatusChip, Textarea } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { ago } from '../../../lib/format'

type F = { id: string; generic_name: string; form: string | null; strengths: string[]; aliases: string[]; uses: number; updated_at: string }
type List = { total: number; forms: string[]; items: F[]; has_more: boolean }
type Un = { spoken: string; times: number; last_heard: string; doctors: string[]; suggestions: { id: string; generic_name: string; form: string | null }[] }
export const FORM_HEX: Record<string, string> = { tablet: '#14B8A6', syrup: '#EC4899', capsule: '#8B5CF6', gel: '#F59E0B', inhaler: '#0EA5E9', injection: '#F43F5E', sachet: '#22C55E', drops: '#6366F1', cream: '#F97316' }

export function Formulary() {
  const [search, setSearch] = useState('')
  const [form, setForm] = useState('')
  const [adding, setAdding] = useState<string | null>(null)
  const [importing, setImporting] = useState(false)
  const list = useQuery({ queryKey: ['scribe', 'formulary', search, form], queryFn: () => api<List>(`/scribe/formulary?limit=200${search ? `&search=${encodeURIComponent(search)}` : ''}${form ? `&form=${form}` : ''}`) })
  const un = useQuery({ queryKey: ['scribe', 'unmatched'], queryFn: () => api<Un[]>('/scribe/formulary/unmatched') })
  return (
    <div className="space-y-5">
      <ModuleHero module="scribe" icon={Pill} title="Clinic formulary" subtitle="Medicine names Scribe matches what the doctor says against"
        stats={[{ label: 'Medicines', value: list.data?.total ?? '…', icon: Pill }, { label: 'Names to decide', value: un.data?.length ?? '…', icon: Ear }]}
        actions={<><Button variant="secondary" icon={Upload} onClick={() => setImporting(true)}>Import list</Button><Button icon={Plus} onClick={() => setAdding('')} className="!bg-white !text-[#0f766e]">Add medicine</Button></>} />

      <Panel title="Heard but not on the list" color="scribe" icon={Ear} action={un.data && <StatusChip status={un.data.length ? 'watch' : 'good'}>{un.data.length} waiting</StatusChip>}>
        <Async q={un}>{(rows) => rows.length === 0 ? <div className="py-4 text-center text-text3">Every spoken name is matched</div> : (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{rows.map((r) => <UnCard key={r.spoken} r={r} onNew={() => setAdding(r.spoken)} />)}</div>
        )}</Async>
      </Panel>

      <Card className="p-5">
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <div className="relative w-full max-w-xs"><Search className="absolute left-3 top-3 size-4 text-text3" />
            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name or brand" className="pl-9" /></div>
          <Chip color="scribe" active={!form} onClick={() => setForm('')}>All forms</Chip>
          {list.data?.forms.map((f) => <Chip key={f} color="scribe" active={form === f} onClick={() => setForm(f)}>{f}</Chip>)}
        </div>
        <Async q={list}>{(d) => (
          <DataTable rows={d.items} rowKey={(r) => r.id} empty={<EmptyState color="scribe" icon={Pill} title="No medicine matches" />}
            columns={[
              { key: 'n', header: 'Medicine', render: (r) => (
                <div className="flex items-center gap-3"><span className="inline-flex size-9 items-center justify-center rounded-xl text-white" style={{ background: FORM_HEX[r.form ?? ''] ?? '#64748B' }}><Pill className="size-4" /></span>
                  <div><div className="font-semibold">{r.generic_name}</div><div className="text-[12.5px] text-text3">{r.form ?? '—'}</div></div></div>) },
              { key: 's', header: 'Strengths', render: (r) => <span className="text-text2">{r.strengths?.join(', ') || '[DOSE]'}</span> },
              { key: 'a', header: 'Also heard as', render: (r) => <div className="flex flex-wrap gap-1">{r.aliases.map((a) => <span key={a} className="rounded-md bg-[#DCFAF5] px-1.5 py-0.5 text-[12px] font-semibold text-[#0f766e]">{a}</span>)}</div> },
              { key: 'u', header: 'Used', render: (r) => <span className="font-semibold tabular-nums">{r.uses}</span> },
              { key: 'c', header: 'Changed', render: (r) => <span className="text-text3 text-[13px]">{ago(r.updated_at)}</span> },
            ]} />
        )}</Async>
      </Card>
      {adding !== null && <AddModal spoken={adding} forms={list.data?.forms ?? []} onClose={() => setAdding(null)} />}
      {importing && <ImportModal onClose={() => setImporting(false)} />}
    </div>
  )
}

function UnCard({ r, onNew }: { r: Un; onNew: () => void }) {
  const qc = useQueryClient()
  const [pick, setPick] = useState(r.suggestions[0]?.id ?? '')
  const go = useMutation({ mutationFn: (b: object) => post('/scribe/formulary/unmatched/resolve', { spoken: r.spoken, ...b }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['scribe'] }) })
  return (
    <div className="rounded-2xl border-2 border-watch/50 bg-[#FFFBEB] p-3.5">
      <div className="flex items-center gap-2">
        <span className="inline-flex size-9 items-center justify-center rounded-xl bg-[#F59E0B] text-white"><Ear className="size-4.5" /></span>
        <div className="flex-1"><div className="font-semibold">“{r.spoken}”</div><div className="text-[12.5px] text-text3">Heard {r.times}× · {ago(r.last_heard)}</div></div>
        <div className="flex -space-x-2">{r.doctors.map((d) => <Avatar key={d} name={d} size={26} />)}</div>
      </div>
      <div className="mt-3 flex gap-2">
        <Select value={pick} onChange={(e) => setPick(e.target.value)} className="flex-1">
          {r.suggestions.map((s) => <option key={s.id} value={s.id}>{s.generic_name} {s.form}</option>)}
          {r.suggestions.length === 0 && <option value="">No close name</option>}
        </Select>
        <Button size="sm" icon={Link2} disabled={!pick} loading={go.isPending} onClick={() => go.mutate({ action: 'alias', formulary_item_id: pick })} className="!bg-[#14B8A6]">Same as</Button>
      </div>
      <div className="mt-2 flex gap-2">
        <Button size="sm" variant="secondary" icon={BookPlus} onClick={onNew}>New medicine</Button>
        <Button size="sm" variant="ghost" icon={Ban} onClick={() => go.mutate({ action: 'not_medicine' })}>Not a medicine</Button>
      </div>
    </div>
  )
}

function AddModal({ spoken, forms, onClose }: { spoken: string; forms: string[]; onClose: () => void }) {
  const qc = useQueryClient()
  const [name, setName] = useState(spoken)
  const [form, setForm] = useState(forms[0] ?? 'tablet')
  const [aliases, setAliases] = useState(spoken)
  const save = useMutation({
    mutationFn: () => spoken
      ? post('/scribe/formulary/unmatched/resolve', { spoken, action: 'new', generic_name: name, form })
      : post('/scribe/formulary', { generic_name: name, form, aliases: aliases.split(',').map((a) => a.trim()).filter(Boolean) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['scribe'] }); onClose() },
  })
  return (
    <Modal open onClose={onClose} title={spoken ? `Add “${spoken}” as a new medicine` : 'Add medicine'}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button disabled={!name} loading={save.isPending} onClick={() => save.mutate()}>Add</Button></>}>
      <div className="space-y-3">
        <Field label="Generic name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Form"><div className="flex flex-wrap gap-1.5">{[...new Set([...forms, 'tablet', 'syrup', 'capsule'])].map((f) => <Chip key={f} color="scribe" active={form === f} onClick={() => setForm(f)}>{f}</Chip>)}</div></Field>
        {!spoken && <Field label="Brand names heard" help="Separate with commas"><Input value={aliases} onChange={(e) => setAliases(e.target.value)} /></Field>}
        <div className="text-[12.5px] text-text3">Strength stays [DOSE] until the clinic list sets it.</div>
      </div>
    </Modal>
  )
}

function ImportModal({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient()
  const [csv, setCsv] = useState('generic_name,form,aliases\n')
  const [done, setDone] = useState<number | null>(null)
  const go = useMutation({ mutationFn: () => post<{ added: number }>('/scribe/formulary/import', { csv }), onSuccess: (r) => { setDone(r.added); qc.invalidateQueries({ queryKey: ['scribe', 'formulary'] }) } })
  return (
    <Modal open onClose={onClose} title="Import medicine list"
      footer={<><Button variant="ghost" onClick={onClose}>Close</Button><Button icon={Upload} loading={go.isPending} onClick={() => go.mutate()}>Import</Button></>}>
      <div className="space-y-3">
        <input type="file" accept=".csv" onChange={async (e) => { const f = e.target.files?.[0]; if (f) setCsv(await f.text()) }} className="text-[13.5px]" />
        <Textarea value={csv} onChange={(e) => setCsv(e.target.value)} className="min-h-40 font-mono text-[12.5px]" />
        <div className="text-[12.5px] text-text3">Columns: generic_name, form, aliases (separate aliases with ;)</div>
        {done !== null && <StatusChip status="good">{done} added</StatusChip>}
      </div>
    </Modal>
  )
}
