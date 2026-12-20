import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, Baby, Bone, CheckCircle2, Droplets, Ear, FileText, LayoutTemplate, Plus, Save, Search, Star, Stethoscope, Trash2, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { Async, Button, Card, EmptyState, Field, Input, Modal, ModuleHero, Panel, StatusChip, Toggle, clsx } from '../../../components/ui'
import { useResetOn } from '../../../lib/hooks'
import { api, post, put } from '../../../lib/api'
import { ago } from '../../../lib/format'

type T = { id: string; specialty: string; name: string; status: string; updated_at: string; sections: number; notes: number; is_default: boolean }
type Sec = { key: string; title: string; guidance: string; required: boolean }
type Full = { id: string; name: string; status: string; sections: Sec[] }

const ICON: Record<string, [LucideIcon, string]> = {
  general_medicine: [Stethoscope, '#108A80'], paediatrics: [Baby, '#B5527A'], orthopaedics: [Bone, '#7A5AC8'],
  diabetes: [Droplets, '#3A7CC0'], ent: [Ear, '#D48806'],
}
const look = (s: string) => ICON[Object.keys(ICON).find((k) => s.toLowerCase().includes(k.split('_')[0])) ?? ''] ?? [FileText, '#64748B']
const ST: Record<string, ['good' | 'watch' | 'neutral', string]> = { approved: ['good', 'In use'], draft: ['watch', 'Draft'], retired: ['neutral', 'Retired'] }

export function Templates() {
  const q = useQuery({ queryKey: ['scribe', 'templates'], queryFn: () => api<T[]>('/scribe/templates') })
  const [sel, setSel] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [find, setFind] = useState('')
  const current = sel ?? q.data?.find((t) => t.is_default)?.id ?? q.data?.[0]?.id ?? null
  return (
    <div className="space-y-5">
      <ModuleHero module="scribe" icon={LayoutTemplate} title="Note templates" subtitle="The sections a draft note is written into"
        stats={[{ label: 'Templates', value: q.data?.length ?? '…', icon: LayoutTemplate }, { label: 'In use', value: q.data?.filter((t) => t.status === 'approved').length ?? '…', icon: CheckCircle2 }]}
        actions={<Button icon={Plus} onClick={() => setAdding(true)} className="!bg-white !text-[#0f766e]">New template</Button>} />
      <Async q={q}>{(list) => (
        <div className="grid gap-5 lg:grid-cols-[340px_1fr]">
          <div className="space-y-2">
            {list.length > 12 && <div className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-text3" /><Input className="pl-9" placeholder={`Find a template (${list.length})`} value={find} onChange={(e) => setFind(e.target.value)} /></div>}
            {list.filter((t) => !find || `${t.name} ${t.specialty}`.toLowerCase().includes(find.toLowerCase())).map((t) => {
              const [Icon, hex] = look(t.specialty)
              return (
                <button key={t.id} type="button" onClick={() => setSel(t.id)}
                  className={clsx('flex w-full cursor-pointer items-center gap-3 rounded-lg border-2 bg-white p-3 text-left transition', current === t.id ? 'border-[#108A80] ' : 'border-transparent hover:border-line')}>
                  <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: hex }}><Icon className="size-[18px]" /></span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5 font-semibold">{t.name}{t.is_default && <Star className="size-3.5 fill-[#D48806] text-[#D48806]" />}</div>
                    <div className="text-[12.5px] text-text3">{t.sections} sections · {t.notes} notes</div>
                  </div>
                  <StatusChip status={ST[t.status]?.[0] ?? 'neutral'}>{ST[t.status]?.[1] ?? t.status}</StatusChip>
                </button>
              )
            })}
          </div>
          {current ? <Editor key={current} id={current} meta={list.find((t) => t.id === current)!} /> : <Card><EmptyState color="scribe" title="No templates yet" /></Card>}
        </div>
      )}</Async>
      {adding && <NewModal onClose={() => setAdding(false)} onMade={(id) => { setAdding(false); setSel(id) }} />}
    </div>
  )
}

function Editor({ id, meta }: { id: string; meta: T }) {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['scribe', 'template', id], queryFn: () => api<Full>(`/scribe/templates/${id}`) })
  const [name, setName] = useState('')
  const [secs, setSecs] = useState<Sec[]>([])
  const [saved, setSaved] = useState(false)
  useResetOn([q.data], () => { if (q.data) { setName(q.data.name); setSecs(q.data.sections.map(({ key, title, guidance, required }) => ({ key, title, guidance, required }))) } })
  const save = useMutation({ mutationFn: (status?: string) => put(`/scribe/templates/${id}`, { name, sections: secs, status }),
    onSuccess: () => { setSaved(true); qc.invalidateQueries({ queryKey: ['scribe', 'template'] }); qc.invalidateQueries({ queryKey: ['scribe', 'templates'] }) } })
  const dirty = q.data && (name !== q.data.name || JSON.stringify(secs) !== JSON.stringify(q.data.sections.map(({ key, title, guidance, required }) => ({ key, title, guidance, required }))))
  const upd = (i: number, p: Partial<Sec>) => { setSaved(false); setSecs((s) => s.map((x, j) => (j === i ? { ...x, ...p } : x))) }
  const move = (i: number, d: number) => setSecs((s) => { const n = [...s]; const [x] = n.splice(i, 1); n.splice(i + d, 0, x); return n })
  const [Icon, hex] = look(meta.specialty)
  return (
    <Panel title={<span className="flex items-center gap-2"><span className="inline-flex size-8 items-center justify-center rounded-lg border border-line bg-white" style={{ color: hex }}><Icon className="size-4" /></span>{meta.name}</span>}
      color="scribe" action={<span className="text-[12.5px] text-text3">Changed {ago(meta.updated_at)}</span>}>
      <Async q={q}>{() => (
        <div className="space-y-4">
          <Field label="Template name"><Input value={name} onChange={(e) => { setSaved(false); setName(e.target.value) }} /></Field>
          <div className="space-y-2">
            {secs.map((s, i) => (
              <div key={i} className="flex items-start gap-2 rounded-lg border border-line bg-mist/50 p-3">
                <span className="mt-2 inline-flex size-7 shrink-0 items-center justify-center rounded-full bg-[#108A80] text-[12.5px] font-semibold text-white">{i + 1}</span>
                <div className="grid flex-1 gap-2 md:grid-cols-[1fr_1.6fr]">
                  <Input value={s.title} placeholder="Section" onChange={(e) => upd(i, { title: e.target.value, key: s.key || e.target.value.toLowerCase().replace(/\W+/g, '_') })} />
                  <Input value={s.guidance} placeholder="What goes here (optional)" onChange={(e) => upd(i, { guidance: e.target.value })} />
                </div>
                <div className="mt-1 flex items-center gap-1">
                  <Toggle checked={s.required} onChange={(v) => upd(i, { required: v })} label="Must fill" />
                  <button type="button" disabled={i === 0} onClick={() => move(i, -1)} className="inline-flex size-8 cursor-pointer items-center justify-center rounded-lg text-text3 hover:bg-white disabled:opacity-30"><ArrowUp className="size-4" /></button>
                  <button type="button" disabled={i === secs.length - 1} onClick={() => move(i, 1)} className="inline-flex size-8 cursor-pointer items-center justify-center rounded-lg text-text3 hover:bg-white disabled:opacity-30"><ArrowDown className="size-4" /></button>
                  <button type="button" onClick={() => setSecs((x) => x.filter((_, j) => j !== i))} className="inline-flex size-8 cursor-pointer items-center justify-center rounded-lg text-text3 hover:bg-white hover:text-critical"><Trash2 className="size-4" /></button>
                </div>
              </div>
            ))}
            <Button variant="secondary" size="sm" icon={Plus} onClick={() => setSecs((s) => [...s, { key: `section_${s.length + 1}`, title: '', guidance: '', required: false }])}>Add section</Button>
          </div>
          <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
            {save.error && <span className="text-[13.5px] text-critical">{save.error.message}</span>}
            {saved && !dirty && <StatusChip status="good">Saved</StatusChip>}
            <span className="flex-1" />
            {meta.status === 'draft' && <Button variant="secondary" icon={CheckCircle2} onClick={() => save.mutate('approved')}>Approve for use</Button>}
            <Button icon={Save} disabled={!dirty} loading={save.isPending} onClick={() => save.mutate(undefined)} className="!bg-[#108A80]">Save</Button>
          </div>
          <div className="text-[12.5px] text-text3">Notes already signed keep the sections they were written with.</div>
        </div>
      )}</Async>
    </Panel>
  )
}

function NewModal({ onClose, onMade }: { onClose: () => void; onMade: (id: string) => void }) {
  const [name, setName] = useState('')
  const make = useMutation({ mutationFn: () => post<{ id: string }>('/scribe/templates', { name }), onSuccess: (r) => onMade(r.id) })
  return (
    <Modal open onClose={onClose} title="New template"
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button disabled={!name} loading={make.isPending} onClick={() => make.mutate()}>Create draft</Button></>}>
      <Field label="Name" help="Starts with Complaints, Assessment and Plan"><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Cardiology review" /></Field>
    </Modal>
  )
}
