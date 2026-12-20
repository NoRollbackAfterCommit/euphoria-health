import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, ArrowRight, AudioLines, Bot, CloudOff, Cpu, DatabaseBackup, FileScan, HardDrive, Link2, PenLine, PersonStanding, RotateCw, Scale, ShieldCheck, Smartphone, Volume2, WifiOff, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Async, Button, Card, DataTable, Modal, PageTitle, Panel, ProgressRing, StatusChip } from '../../../components/ui'
import { BarsChart } from '../../../components/charts'
import { api, post } from '../../../lib/api'
import { useDeployment } from '../../../lib/deployment'
import { ago, fmtDateTime, fmtTime } from '../../../lib/format'
import { EngineChip, ModuleIcon, where, type Engine } from '../lib'

type Sys = {
  engines: Engine[]; by_hour: { hour: string; document_reader: number; speech: number; note_model: number }[]
  by_module: { module: string; name: string; n: number }[]; cloud_calls: number; works_offline: boolean; model_updates: string
  storage: { used_tb: number; total_tb: number; parts: { name: string; tb: number }[] }
  backup: { at: string; status: string; size_gb: number } | null; connections: { total: number; failing: number }
}

const ENGINE_LOOK: Record<string, { icon: LucideIcon; c1: string; c2: string }> = {
  document_reader: { icon: FileScan, c1: '#3B5BDB', c2: '#4AA3B5' }, speech_to_text: { icon: AudioLines, c1: '#108A80', c2: '#3A7CC0' },
  text_to_speech: { icon: Volume2, c1: '#B5527A', c2: '#7A5AC8' }, note_model: { icon: PenLine, c1: '#7A5AC8', c2: '#B5527A' },
  pose_tracker: { icon: PersonStanding, c1: '#17A05D', c2: '#108A80' }, rules: { icon: Scale, c1: '#D48806', c2: '#D9822B' },
}
const PARTS = ['#3B5BDB', '#108A80', '#7A5AC8', '#D48806']

export function LocalAI() {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['platform', 'ai'], queryFn: () => api<Sys>('/platform/ai') })
  const restart = useMutation({ mutationFn: (id: string) => post(`/platform/ai/engines/${id}/restart`), onSuccess: () => qc.invalidateQueries({ queryKey: ['platform'] }) })
  const backup = useMutation({ mutationFn: () => post('/platform/ai/backup'), onSuccess: () => qc.invalidateQueries({ queryKey: ['platform', 'ai'] }) })
  const [activity, setActivity] = useState(false)
  const dep = useDeployment()
  const place = dep.cloud ? 'on this staging server' : 'inside the hospital'

  return (
    <div className="space-y-5">
      <PageTitle title="Local AI and system" subtitle={`Engines that read, listen and draft, ${place}${dep.demoAI ? ' (demonstration mode: built-in sample output, no models installed)' : ''}`}
        actions={<Button variant="secondary" icon={Activity} onClick={() => setActivity(true)}>What the engines did today</Button>} />
      <Async q={q}>{(s) => (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {s.engines.map((e) => {
              const look = ENGINE_LOOK[e.key] ?? ENGINE_LOOK.rules
              const I = look.icon
              return (
                <Card key={e.id} className="overflow-hidden">
                  <div className="flex items-center gap-3 border-b border-line p-4">
                    <span className="inline-flex size-9 items-center justify-center rounded-lg" style={{ background: `${look.c1}14`, color: look.c1 }}><I className="size-[18px]" /></span>
                    <div className="min-w-0 flex-1"><div className="text-[15px] font-semibold leading-5">{e.name}</div><div className="truncate text-[12.5px] text-text3">{e.model_name ?? 'Rules'} · v{e.model_version}</div></div>
                    <EngineChip status={e.status} />
                  </div>
                  <div className="flex items-center gap-4 p-4">
                    <ProgressRing value={e.done_today} max={Math.max(40, e.done_today)} size={62} color={look.c1} label={<span className="text-[15px] font-semibold">{e.done_today}</span>} />
                    <div className="grid flex-1 grid-cols-2 gap-x-3 gap-y-1 text-[13px]">
                      <span className="text-text3">Runs on</span><b className="truncate">{where(e.runs_on)}</b>
                      <span className="text-text3">Queue</span><b>{e.queue ? `${e.queue} waiting` : 'Empty'}</b>
                      <span className="text-text3">Average</span><b>{e.avg_seconds ? `${e.avg_seconds} s` : '—'}</b>
                      <span className="text-text3">Restarted</span><b>{ago(e.last_restart_at)}</b>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 border-t border-line px-4 py-2.5">
                    {e.failed_today > 0 ? <StatusChip status="watch">{e.failed_today} failed today</StatusChip> : <span className="text-[12.5px] text-text3">No failures today</span>}
                    {e.runs_on === 'phone' ? <span className="ml-auto inline-flex items-center gap-1 text-[12.5px] font-semibold text-[#0b7285]"><Smartphone className="size-3.5" />Runs on each phone</span>
                      : <Button size="sm" variant="ghost" icon={RotateCw} className="ml-auto" loading={restart.isPending && restart.variables === e.id} onClick={() => restart.mutate(e.id)}>Restart</Button>}
                  </div>
                </Card>
              )
            })}
          </div>

          <div className="grid gap-5 xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
            <Panel title="Jobs per hour" icon={Bot}>
              <BarsChart height={230} x="hour" stacked data={s.by_hour}
                series={[{ key: 'document_reader', label: 'Document reader', color: '#3B5BDB' }, { key: 'speech', label: 'Speech', color: '#108A80' }, { key: 'note_model', label: 'Note model', color: '#7A5AC8' }]} />
            </Panel>
            <Card className="p-5">
              <div className="flex items-center gap-3"><span className="inline-flex size-9 items-center justify-center rounded-lg bg-scribe-100 text-[#0b6a62]"><CloudOff className="size-[18px]" /></span>
                <div><h2 className="text-[16px]">No cloud AI is called</h2><p className="text-[13px] text-text3">{dep.cloud ? 'Everything runs on this staging server; no external AI service is used' : 'Everything runs in the hospital server room'}</p></div></div>
              <div className="mt-5 grid grid-cols-3 gap-3">
                {[{ i: CloudOff, k: 'Cloud calls', v: String(s.cloud_calls) }, { i: WifiOff, k: 'Works offline', v: s.works_offline ? 'Yes' : 'No' }, { i: ShieldCheck, k: 'Model updates', v: 'Manual' }].map((f) => (
                  <div key={f.k} className="rounded-lg bg-subtle border border-line p-3 text-center"><f.i className="mx-auto size-5 text-[#0b6a62]" /><div className="mt-1.5 text-[20px] font-semibold tabular-nums">{f.v}</div><div className="text-[12px] text-text3">{f.k}</div></div>
                ))}
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                {s.by_module.map((m) => <span key={m.module} className="inline-flex items-center gap-1.5 rounded-full bg-subtle border border-line py-0.5 pl-0.5 pr-2.5 text-[12.5px]"><ModuleIcon module={m.module} size={22} />{m.name} <b>{m.n}</b></span>)}
              </div>
            </Card>
          </div>

          <div className="grid gap-5 lg:grid-cols-3">
            <Panel title="Storage" icon={HardDrive}>
              <div className="flex items-end gap-2"><span className="text-[24px] font-semibold leading-8 tabular-nums">{s.storage.used_tb} TB</span><span className="mb-1 text-text3 text-[14px]">of {s.storage.total_tb} TB</span></div>
              <div className="mt-3 flex h-4 overflow-hidden rounded-full bg-line">
                {s.storage.parts.map((p, i) => <div key={p.name} style={{ width: `${(p.tb / s.storage.total_tb) * 100}%`, background: PARTS[i] }} title={p.name} />)}
              </div>
              <div className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1.5 text-[13px]">
                {s.storage.parts.map((p, i) => <span key={p.name} className="flex items-center gap-2"><span className="size-2.5 rounded-full" style={{ background: PARTS[i] }} />{p.name}<b className="ml-auto">{p.tb} TB</b></span>)}
              </div>
            </Panel>
            <Panel title="Backup" icon={DatabaseBackup} color="physio">
              {s.backup ? <div className="space-y-2"><StatusChip status="good">Complete</StatusChip><div className="text-[19px] font-semibold leading-7">{fmtDateTime(s.backup.at)}</div><div className="text-[13px] text-text3">{s.backup.size_gb} GB · {ago(s.backup.at)}</div></div>
                : <StatusChip status="watch">No backup yet</StatusChip>}
              <Button className="mt-4" variant="secondary" icon={DatabaseBackup} loading={backup.isPending} onClick={() => backup.mutate()}>Back up now</Button>
            </Panel>
            <Panel title="Connections" icon={Link2} color="eldercare">
              <div className="flex items-center gap-4">
                <ProgressRing value={s.connections.total - s.connections.failing} max={s.connections.total} size={76} color="#17A05D" label={<span className="text-[15px] font-semibold">{s.connections.total - s.connections.failing}/{s.connections.total}</span>} />
                <div className="space-y-1.5">{s.connections.failing > 0 ? <StatusChip status="critical">{s.connections.failing} failed</StatusChip> : <StatusChip status="good">All working</StatusChip>}
                  <Link to="/admin/connections" className="flex items-center gap-1 text-[14px] font-semibold text-cobalt-text">See connections <ArrowRight className="size-4" /></Link>
                  <Link to="/admin/consent" className="flex items-center gap-1 text-[14px] font-semibold text-cobalt-text">Consent and privacy <ArrowRight className="size-4" /></Link></div>
              </div>
            </Panel>
          </div>
        </>
      )}</Async>
      {activity && <ActivityModal onClose={() => setActivity(false)} />}
    </div>
  )
}

type Job = { id: string; engine: string; module: string; status: string; queued_at: string; duration_ms: number | null; error: string | null }
function ActivityModal({ onClose }: { onClose: () => void }) {
  const q = useQuery({ queryKey: ['platform', 'ai-activity'], queryFn: () => api<Job[]>('/platform/ai/activity') })
  return (
    <Modal open wide onClose={onClose} title={<span className="flex items-center gap-2"><Cpu className="size-5 text-cobalt" />Today's engine work</span>}>
      <Async q={q}>{(rows) => (
        <DataTable rows={rows} rowKey={(r) => r.id} columns={[
          { key: 't', header: 'Time', render: (r) => fmtTime(r.queued_at) },
          { key: 'e', header: 'Engine', render: (r) => <b>{r.engine}</b> },
          { key: 'm', header: 'For', render: (r) => <ModuleIcon module={r.module} size={26} /> },
          { key: 'd', header: 'Took', render: (r) => (r.duration_ms ? `${(r.duration_ms / 1000).toFixed(1)} s` : '—') },
          { key: 's', header: 'State', render: (r) => r.status === 'done' ? <StatusChip status="good">Done</StatusChip> : r.status === 'failed' ? <StatusChip status="critical">{r.error ?? 'Failed'}</StatusChip> : <StatusChip status="watch">{r.status === 'running' ? 'Running' : 'Waiting'}</StatusChip> },
        ]} />
      )}</Async>
    </Modal>
  )
}
