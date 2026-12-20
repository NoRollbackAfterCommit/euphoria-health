import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, ArrowRight, BedDouble, Bug, CheckCircle2, Eye, FileText, Microscope, PlugZap, Syringe } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Button, Card, IconBubble, Modal, ModuleHero, Panel, ProgressRing, QueueRow, SampleDataChip, StatusChip, clsx } from '../../../components/ui'
import { api } from '../../../lib/api'
import { fmtTime, fmtDay } from '../../../lib/format'
import { bedStateMeta, waitLabel, wardStateMeta, WardStateChip } from '../lib'
import type { Overview, Ward, WardDetail } from '../types'

function WardTile({ w, onOpen }: { w: Ward; onOpen: () => void }) {
  const m = wardStateMeta[w.state]
  return (
    <button onClick={onOpen} className="group relative overflow-hidden text-left rounded-lg border border-line bg-white p-3.5 transition-colors hover:border-strong-line cursor-pointer">
      {w.state !== 'routine' && <span className="absolute inset-x-0 top-0 h-[3px]" style={{ background: m.hex }} aria-hidden />}
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <div className="text-[14px] font-semibold leading-5 truncate">{w.name}</div>
          <div className="text-[12.5px] text-text3">{w.code} · {w.occupied}/{w.beds} beds</div>
        </div>
        <span className="inline-flex size-7 items-center justify-center rounded-md" style={{ background: m.tint, color: m.hex }}><m.icon className="size-4" /></span>
      </div>
      <div className="mt-2.5 grid grid-cols-10 gap-[3px]">
        {w.beds_list.map((b) => (
          <span key={b.bed} title={`Bed ${b.bed}: ${bedStateMeta[b.state].label}`} className={clsx('h-3.5 rounded-[4px]', b.state === 'cluster' && 'animate-pulse')}
            style={{ background: bedStateMeta[b.state].hex }} />
        ))}
      </div>
      <div className="mt-2.5 flex items-center gap-2">
        <WardStateChip state={w.state} />
        <span className="ml-auto inline-flex items-center gap-1 text-[12.5px] font-semibold text-text2"><Microscope className="size-3.5" />{w.positives_7d}</span>
      </div>
      {w.note && w.state !== 'routine' && <div className="mt-1.5 text-[13px] font-medium truncate" style={{ color: m.hex }}>{w.note}</div>}
    </button>
  )
}

function WardModal({ id, onClose }: { id: string | null; onClose: () => void }) {
  const q = useQuery({ queryKey: ['infection', 'ward', id], queryFn: () => api<WardDetail>(`/infection/wards/${id}`), enabled: !!id })
  return (
    <Modal open={!!id} onClose={onClose} title={q.data ? q.data.name : 'Ward'} wide>
      <Async q={q}>{(w) => (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2"><WardStateChip state={w.state} /><span className="text-text3 text-[13px]">Floor {w.floor} · {w.beds} beds</span></div>
          <div>
            <div className="mb-1.5 text-[13px] font-semibold text-text3">Last 14 days</div>
            <div className="flex gap-1">
              {[...w.history].reverse().map((h) => <span key={h.as_of} title={`${fmtDay(h.as_of)}: ${wardStateMeta[h.state].label}`} className="h-6 flex-1 rounded-md" style={{ background: wardStateMeta[h.state].hex }} />)}
            </div>
          </div>
          <div className="space-y-2">
            {w.cultures.length === 0 && <div className="text-text3 text-[14px]">No cultures in 30 days</div>}
            {w.cultures.map((c) => (
              <div key={c.id} className="flex items-center gap-3 rounded-lg border border-line px-3 py-2">
                <IconBubble icon={c.organism ? Bug : CheckCircle2} color={c.organism ? 'infection' : 'physio'} size="sm" />
                <div className="min-w-0 flex-1"><div className="font-semibold truncate">{c.organism ?? 'No growth'}</div><div className="text-[12.5px] text-text3">{c.patient} · {c.sample_type} · {fmtDay(c.collected_at)}</div></div>
                {c.resistance_pattern && <span className="max-w-[220px] truncate text-[12.5px] text-text2">{c.resistance_pattern}</span>}
              </div>
            ))}
          </div>
        </div>
      )}</Async>
    </Modal>
  )
}

export function WardMap() {
  const nav = useNavigate()
  const [open, setOpen] = useState<string | null>(null)
  const q = useQuery({ queryKey: ['infection', 'overview'], queryFn: () => api<Overview>('/infection/overview') })
  return (
    <Async q={q}>{(d) => (
      <div className="space-y-5">
        <ModuleHero module="infection" icon={Bug} title="Ward map" subtitle="Every ward against its own baseline. A flag is a prompt to look, not a diagnosis."
          stats={[{ label: 'Review required', value: d.stats.review_required, icon: AlertTriangle }, { label: 'Watch', value: d.stats.watch, icon: Eye },
            { label: 'Routine', value: d.stats.routine, icon: CheckCircle2 }, { label: 'Positives, 7 days', value: d.stats.positives_7d, icon: Microscope }]} />
        <div className="grid gap-5 xl:grid-cols-[1fr_360px]">
          <Card className="p-5">
            <div className="mb-4 flex flex-wrap items-center gap-3">
              <h2 className="text-[18px] flex-1">Wards by floor</h2>
              <div className="flex flex-wrap gap-3 text-[12.5px] text-text2">
                {Object.entries(bedStateMeta).map(([k, m]) => <span key={k} className="inline-flex items-center gap-1.5"><span className="size-3 rounded-[4px]" style={{ background: m.hex }} />{m.label}</span>)}
              </div>
              <SampleDataChip />
            </div>
            <div className="space-y-4">
              {d.floors.map((f) => (
                <div key={f.floor} className="flex gap-3">
                  <div className="flex w-14 shrink-0 flex-col items-center justify-center rounded-lg bg-mist py-2">
                    <BedDouble className="size-4 text-text3" /><span className="text-[19px] font-semibold leading-7">{f.floor}</span><span className="text-[11px] text-text3">Floor</span>
                  </div>
                  <div className="grid flex-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {f.wards.map((w) => <WardTile key={w.id} w={w} onOpen={() => setOpen(w.id)} />)}
                  </div>
                </div>
              ))}
            </div>
            <p className="mt-4 text-[12.5px] text-text3">States from the import that finished at {fmtTime(d.last_import.finished_at)}. Open a ward to see its cultures.</p>
          </Card>
          <div className="space-y-4">
            {d.urgent && (
              <Card className="border-l-[3px] border-l-critical p-5">
                <div className="flex items-center gap-2"><StatusChip status="critical">Review required</StatusChip><span className="text-[12.5px] text-text3">Waiting {waitLabel(d.urgent.waiting_minutes)}</span></div>
                <h2 className="mt-3 text-[17px] leading-6">Possible cluster in {d.urgent.ward}</h2>
                <div className="mt-3 flex items-center gap-3">
                  <span className="text-[36px] font-semibold leading-none tabular-nums text-critical">{d.urgent.isolate_count}</span>
                  <span className="text-[14px] text-text3"><i>{d.urgent.organism}</i><br />same resistance pattern</span>
                </div>
                <div className="mt-4 grid grid-cols-3 gap-2 text-center">
                  <div className="rounded-lg bg-subtle border border-line p-2"><div className="text-[11.5px] text-text3">Beds</div><div className="font-semibold">{d.urgent.beds.join(', ')}</div></div>
                  <div className="rounded-lg bg-subtle border border-line p-2"><div className="text-[11.5px] text-text3">First</div><div className="font-semibold">{fmtDay(d.urgent.first_isolate_at)}</div></div>
                  <div className="rounded-lg bg-subtle border border-line p-2"><div className="text-[11.5px] text-text3">Latest</div><div className="font-semibold">{fmtDay(d.urgent.last_isolate_at)}</div></div>
                </div>
                <Button className="mt-4 w-full" variant="danger" icon={ArrowRight} onClick={() => nav(`/infection/cluster/${d.urgent!.id}`)}>Review cluster</Button>
              </Card>
            )}
            <Panel title="Also waiting" icon={AlertTriangle} color="infection" bodyClass="space-y-2.5">
              <QueueRow icon={Syringe} color="reports" title={`${d.stats.device_candidates} device candidates`} meta="Intensive care unit"
                right={<StatusChip status={d.stats.device_candidates ? 'critical' : 'good'}>{d.stats.device_candidates ? 'Waiting' : 'Done'}</StatusChip>} onClick={() => nav('/infection/devices')} />
              <QueueRow icon={PlugZap} color="claims" title={d.last_import.status === 'failed' ? 'Pharmacy import failed' : 'All imports done'} meta="Antibiotic use one day behind"
                right={<StatusChip status={d.last_import.status === 'failed' ? 'critical' : 'good'}>{d.last_import.status === 'failed' ? 'Failed' : 'Imported'}</StatusChip>} onClick={() => nav('/infection/connections')} />
              {d.report && (
                <QueueRow icon={FileText} color="eldercare" title="Committee report" meta={`${d.report.ready} of ${d.report.total} sections ready`}
                  right={<ProgressRing value={d.report.ready} max={d.report.total} size={44} stroke={5} color="#3A7CC0" label={`${d.report.ready}/${d.report.total}`} />} onClick={() => nav('/infection/report')} />
              )}
            </Panel>
          </div>
        </div>
        <WardModal id={open} onClose={() => setOpen(null)} />
      </div>
    )}</Async>
  )
}
