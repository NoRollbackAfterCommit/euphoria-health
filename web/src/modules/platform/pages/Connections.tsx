import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowDownLeft, ArrowLeftRight, ArrowUpRight, Building2, FlaskConical, FolderSync, MessageCircle, Pencil, Phone, Pill, Plus, Plug, RotateCw,
  Server, Unplug, Wallet, Zap, type LucideIcon,
} from 'lucide-react'
import { useState } from 'react'
import { Async, Button, Card, EmptyState, Field, Input, Modal, PageTitle, Select, StatusChip, Tabs } from '../../../components/ui'
import { api, patch, post } from '../../../lib/api'
import { ago, fmtTime } from '../../../lib/format'
import { RunDots } from '../lib'

type Conn = {
  id: string; name: string; system_kind: string; method: string; config: Record<string, string>; status: 'ok' | 'failing' | 'off'
  last_exchange_at: string | null; last_error: string | null; runs_24h: number; failed_24h: number; rows_24h: number; direction: string; carries: string | null
  recent: { status: string; rows_read: number; started_at: string }[]; fix_steps?: string[]; waiting_items?: number
}
type F = 'all' | 'ok' | 'failing'

const SYS: Record<string, { icon: LucideIcon; color: string }> = {
  lab_system: { icon: FlaskConical, color: '#8B5CF6' }, his: { icon: Building2, color: '#2545F5' }, pharmacy: { icon: Pill, color: '#22C55E' },
  clinic_software: { icon: Wallet, color: '#F59E0B' }, whatsapp: { icon: MessageCircle, color: '#14B8A6' }, telephony: { icon: Phone, color: '#EC4899' },
  fhir_server: { icon: Server, color: '#0EA5E9' },
}
const METHOD: Record<string, string> = { watched_folder: 'Watched folder', hl7: 'HL7 messages', fhir: 'FHIR API', api: 'API', sip: 'Phone line', email: 'Email', file_export: 'File export' }
const DIR: Record<string, { icon: LucideIcon; label: string }> = { in: { icon: ArrowDownLeft, label: 'Comes in' }, out: { icon: ArrowUpRight, label: 'Goes out' }, both: { icon: ArrowLeftRight, label: 'Both ways' } }

export function Connections() {
  const qc = useQueryClient()
  const [f, setF] = useState<F>('all')
  const [edit, setEdit] = useState<Conn | 'new' | null>(null)
  const q = useQuery({ queryKey: ['platform', 'connections', f], queryFn: () => api<{ counts: Record<F, number>; items: Conn[] }>(`/platform/connections?status=${f}`) })
  const test = useMutation({ mutationFn: (id: string) => post(`/platform/connections/${id}/test`), onSuccess: () => qc.invalidateQueries({ queryKey: ['platform'] }) })
  const failing = q.data?.items.filter((c) => c.status === 'failing') ?? []

  return (
    <div className="space-y-5">
      <PageTitle title="Connections" subtitle="Links to the hospital's own systems" actions={<Button icon={Plus} onClick={() => setEdit('new')}>Add a connection</Button>} />
      {failing.map((c) => {
        const s = SYS[c.system_kind] ?? SYS.his
        return (
          <Card key={c.id} className="overflow-hidden border-critical/40">
            <div className="flex flex-wrap items-center gap-4 bg-gradient-to-r from-[#e11d48] via-[#f43f5e] to-[#fb923c] p-5 text-white">
              <span className="inline-flex size-14 items-center justify-center rounded-2xl bg-white/20"><Unplug className="size-7" /></span>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 text-[13px] font-semibold text-white/90"><s.icon className="size-4" />{c.name} · {METHOD[c.method]}</div>
                <h2 className="text-[22px] leading-7">No data since {fmtTime(c.last_exchange_at)}</h2>
                <p className="text-[14px] text-white/85">{c.last_error}</p>
              </div>
              {c.waiting_items ? <div className="rounded-2xl bg-white/20 px-4 py-2 text-center"><div className="font-heading text-[26px] leading-7">{c.waiting_items}</div><div className="text-[12px]">reports waiting</div></div> : null}
            </div>
            <div className="grid gap-3 p-5 md:grid-cols-3">
              {c.fix_steps?.map((step, i) => (
                <div key={i} className="flex items-start gap-3 rounded-2xl bg-mist p-3">
                  <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-full font-bold text-white" style={{ background: ['#F43F5E', '#F59E0B', '#22C55E'][i] }}>{i + 1}</span>
                  <span className="text-[14px]">{step}</span>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t border-line px-5 py-3">
              <RunDots runs={c.recent} /><span className="text-[12.5px] text-text3">last 12 checks</span>
              <Button className="ml-auto" variant="secondary" icon={Pencil} onClick={() => setEdit(c)}>Edit connection</Button>
              <Button icon={RotateCw} loading={test.isPending && test.variables === c.id} onClick={() => test.mutate(c.id)}>Try again</Button>
            </div>
          </Card>
        )
      })}

      {q.data && <Tabs value={f} onChange={setF} items={[{ value: 'all', label: 'All', count: q.data.counts.all }, { value: 'ok', label: 'Working', count: q.data.counts.ok }, { value: 'failing', label: 'Failed', count: q.data.counts.failing }]} />}
      <Async q={q}>{(d) => d.items.length === 0 ? <Card><EmptyState icon={Plug} title="No connections here" /></Card> : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {d.items.map((c) => {
            const s = SYS[c.system_kind] ?? SYS.his
            const dir = DIR[c.direction] ?? DIR.in
            return (
              <Card key={c.id} className="p-4">
                <div className="flex items-center gap-3">
                  <span className="inline-flex size-12 items-center justify-center rounded-2xl text-white" style={{ background: `linear-gradient(135deg, ${s.color}, ${s.color}aa)` }}><s.icon className="size-6" /></span>
                  <div className="min-w-0 flex-1 leading-tight"><div className="truncate font-heading text-[16.5px]">{c.name}</div><div className="truncate text-[12.5px] text-text3">{c.carries}</div></div>
                  {c.status === 'ok' ? <StatusChip status="good">Working</StatusChip> : c.status === 'failing' ? <StatusChip status="critical">Failed</StatusChip> : <StatusChip status="neutral">Off</StatusChip>}
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <span className="inline-flex items-center gap-1 rounded-full bg-cobalt-tint px-2.5 py-0.5 text-[12.5px] font-semibold text-cobalt-text"><FolderSync className="size-3.5" />{METHOD[c.method]}</span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-mist px-2.5 py-0.5 text-[12.5px] font-semibold text-text2"><dir.icon className="size-3.5" />{dir.label}</span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-mist px-2.5 py-0.5 text-[12.5px] font-semibold text-text2"><Zap className="size-3.5" />{c.rows_24h} today</span>
                </div>
                <div className="mt-3 flex items-center gap-2 border-t border-line pt-3">
                  <RunDots runs={c.recent} />
                  <span className="ml-auto text-[12.5px] text-text3">{ago(c.last_exchange_at)}</span>
                  <Button size="sm" variant="ghost" icon={Pencil} onClick={() => setEdit(c)} aria-label="Edit" />
                  <Button size="sm" variant="secondary" icon={RotateCw} loading={test.isPending && test.variables === c.id} onClick={() => test.mutate(c.id)}>{c.status === 'failing' ? 'Try again' : 'Test'}</Button>
                </div>
              </Card>
            )
          })}
        </div>
      )}</Async>
      {edit && <EditModal c={edit === 'new' ? null : edit} onClose={() => setEdit(null)} />}
    </div>
  )
}

function EditModal({ c, onClose }: { c: Conn | null; onClose: () => void }) {
  const qc = useQueryClient()
  const [name, setName] = useState(c?.name ?? '')
  const [kind, setKind] = useState(c?.system_kind ?? 'his')
  const [method, setMethod] = useState(c?.method ?? 'hl7')
  const [direction, setDirection] = useState(c?.direction ?? 'in')
  const [carries, setCarries] = useState(c?.carries ?? '')
  const save = useMutation({
    mutationFn: () => c ? patch(`/platform/connections/${c.id}`, { name, method, config: { direction, carries } })
      : post('/platform/connections', { name, system_kind: kind, method, config: { direction, carries } }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['platform', 'connections'] }); onClose() },
  })
  return (
    <Modal open onClose={onClose} title={c ? 'Edit connection' : 'Add a connection'} footer={<Button disabled={!name} loading={save.isPending} onClick={() => save.mutate()}>Save</Button>}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="System"><Select disabled={!!c} value={kind} onChange={(e) => setKind(e.target.value)}>{Object.keys(SYS).map((k) => <option key={k} value={k}>{k.replace(/_/g, ' ')}</option>)}</Select></Field>
        <Field label="Method"><Select value={method} onChange={(e) => setMethod(e.target.value)}>{Object.entries(METHOD).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></Field>
        <Field label="Direction"><Select value={direction} onChange={(e) => setDirection(e.target.value)}>{Object.entries(DIR).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</Select></Field>
        <div className="sm:col-span-2"><Field label="What moves"><Input value={carries} onChange={(e) => setCarries(e.target.value)} /></Field></div>
      </div>
      {save.error && <p className="mt-3 text-critical text-[14px]">{(save.error as Error).message}</p>}
    </Modal>
  )
}
