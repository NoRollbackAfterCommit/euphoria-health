import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, ArrowRight, CheckCircle2, CloudOff, Cpu, FlaskConical, Inbox, LayoutGrid, UserCheck } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Async, Button, clsx, EmptyState, ModuleHero, Panel, Sparkline, StatusChip, Tabs } from '../../../components/ui'
import { Donut } from '../../../components/charts'
import { api } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { useDeployment } from '../../../lib/deployment'
import { moduleByKey } from '../../registry'
import { moduleTheme } from '../../theme'
import type { ModuleKey } from '../../types'
import { EngineChip, ModuleIcon, WaitChip, moduleBase, where, type Counts, type Engine, type Task } from '../lib'

type Home = {
  greeting: string; first_name: string; organisation: { name: string; city: string }
  stats: { waiting: number; urgent: number; mine: number; done_today: number }; counts: Counts
  modules: { key: ModuleKey; name: string; waiting: number; urgent: number; oldest_minutes: number; trend: number[] }[]
  queue: Task[]; engines: Engine[]; ai: { cloud_calls: number; busy: number; down: number }; unread_alerts: number
}

export function SuiteHome() {
  const home = useQuery({ queryKey: ['platform', 'home'], queryFn: () => api<Home>('/platform/home') })
  return <Async q={home}>{(h) => <HomeBody h={h} />}</Async>
}

function HomeBody({ h }: { h: Home }) {
  const nav = useNavigate()
  const { can } = useAuth()
  const { hospitalAI } = useDeployment()
  return (
    <div className="space-y-6">
      <ModuleHero module="platform" icon={LayoutGrid} title={`${h.greeting}, ${h.first_name}`}
        subtitle={`${h.stats.waiting} things are waiting for a person · ${h.organisation.name}, ${h.organisation.city}`}
        actions={<Button variant="secondary" icon={Inbox} onClick={() => nav('/tasks')}>My tasks</Button>}
        stats={[
          { label: 'Waiting', value: h.stats.waiting, icon: Inbox },
          { label: 'Urgent', value: h.stats.urgent, icon: AlertTriangle },
          { label: 'Assigned to me', value: h.stats.mine, icon: UserCheck },
          { label: 'Done today', value: h.stats.done_today, icon: CheckCircle2 },
        ]} />

      {/* Module overview: one quiet card per module, accent shown as a dot */}
      <section aria-label="Modules">
        <h2 className="mb-3 text-[15px]">Modules</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {h.modules.map((m) => <ModuleCard key={m.key} m={m} />)}
          {(() => {
            const cls = 'group flex flex-col rounded-[10px] border border-line bg-white p-4 transition-colors hover:border-strong-line'
            const body = (
              <>
                <div className="flex items-center gap-2 text-[13.5px] font-medium">
                  <Cpu className="size-4 text-[#0b6a62]" strokeWidth={1.9} aria-hidden /><span className="flex-1">{hospitalAI ? 'Local AI' : 'AI engines'}</span>
                  <AiWhere hospital="0 cloud calls" className="font-normal" />
                </div>
                <div className="mt-3 flex items-baseline gap-1.5">
                  <span className="text-[26px] leading-8 font-semibold tabular-nums">{h.engines.length}</span>
                  <span className="text-[13px] text-text3">engines</span>
                </div>
              </>
            )
            // Administrators open the Local AI page; everyone else sees the status only.
            return can('platform') ? <Link to="/admin/ai" className={cls}>{body}</Link> : <div className={cls}>{body}</div>
          })()}
        </div>
      </section>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <QueuePanel counts={h.counts} />
        <div className="space-y-6">
          <EnginesStrip engines={h.engines} />
          <Panel title="Waiting by module" icon={LayoutGrid}>
            {h.stats.waiting ? (
              <Donut height={150} center={h.stats.waiting}
                data={h.modules.filter((m) => m.waiting).map((m) => ({ name: m.name, value: m.waiting, color: moduleTheme[m.key].hex }))} />
            ) : <EmptyState icon={CheckCircle2} title="Nothing waiting" />}
          </Panel>
        </div>
      </div>
    </div>
  )
}

function ModuleCard({ m }: { m: Home['modules'][number] }) {
  const t = moduleTheme[m.key]
  const I = moduleByKey[m.key].icon
  return (
    <Link to={moduleBase(m.key)} className="group flex flex-col rounded-[10px] border border-line bg-white p-4 transition-colors hover:border-strong-line">
      <div className="flex items-center gap-2 text-[13.5px] font-medium">
        <I className="size-4" style={{ color: t.hex }} strokeWidth={1.9} aria-hidden />
        <span className="min-w-0 flex-1 truncate">{m.name}</span>
        <ArrowRight className="size-3.5 text-[#98a2b3] opacity-0 transition-opacity group-hover:opacity-100" aria-hidden />
      </div>
      <div className="mt-3 flex items-end gap-2">
        <div className="flex items-baseline gap-1.5">
          <span className="text-[26px] leading-8 font-semibold tabular-nums">{m.waiting}</span>
          <span className="text-[13px] text-text3">waiting</span>
        </div>
        <span className="ml-auto"><Sparkline data={m.trend} color={t.hex} width={72} height={26} /></span>
      </div>
      <div className="mt-2 h-6">
        {m.urgent > 0 ? <StatusChip status="critical">{m.urgent} urgent</StatusChip> : <span className="text-[12px] text-text3">No urgent items</span>}
      </div>
    </Link>
  )
}

function QueuePanel({ counts }: { counts: Counts }) {
  const [filter, setFilter] = useState<'all' | 'mine' | 'urgent'>('all')
  const nav = useNavigate()
  const tasks = useQuery({ queryKey: ['platform', 'tasks', filter], queryFn: () => api<{ items: Task[] }>(`/platform/tasks?filter=${filter}`) })
  return (
    <Panel title="What needs you" icon={Inbox}
      action={<Tabs value={filter} onChange={setFilter} items={[
        { value: 'all', label: 'All', count: counts.all }, { value: 'mine', label: 'Mine', count: counts.mine },
        { value: 'urgent', label: 'Urgent', count: counts.urgent, icon: AlertTriangle }]} />}>
      <Async q={tasks}>{(d) => d.items.length === 0 ? <EmptyState icon={CheckCircle2} title="All clear" hint="Nothing is waiting here." /> : (
        <div className="-mx-5 divide-y divide-line border-y border-line">
          {d.items.slice(0, 8).map((t) => (
            <div key={t.id} onClick={() => nav(`/tasks?id=${t.id}`)}
              className="relative flex cursor-pointer items-center gap-3 px-3 py-2.5 transition-colors hover:bg-subtle">
              {t.priority === 'urgent' && <span className="absolute left-0 top-2 bottom-2 w-[3px] rounded-r-full bg-critical" aria-label="Urgent" />}
              <ModuleIcon module={t.module} size={32} />
              <div className="min-w-0 flex-1">
                <div className="truncate font-medium">{t.title}</div>
                <div className="truncate text-[12.5px] text-text3">{t.module_name} · {t.patient ?? t.place ?? '—'}</div>
              </div>
              <WaitChip t={t} />
              <Button size="sm" variant="secondary" className="hidden md:inline-flex" onClick={(e) => { e.stopPropagation(); nav(moduleBase(t.module)) }}>{t.next_step}</Button>
            </div>
          ))}
          {d.items.length > 8 && <Link to="/tasks" className="block py-2.5 text-center text-[13px] font-medium text-cobalt-text hover:underline">See all {d.items.length}</Link>}
        </div>
      )}</Async>
    </Panel>
  )
}

/** "No cloud" only on a hospital's own server with real engines; otherwise say what this server really is. */
function AiWhere({ hospital, className }: { hospital: string; className?: string }) {
  const d = useDeployment()
  if (!d.known) return null
  const [Icon, text] = d.hospitalAI ? [CloudOff, hospital] : [FlaskConical, d.demoAI ? 'Demonstration mode' : 'Staging environment']
  return <span className={clsx('inline-flex items-center gap-1 text-[12px] text-text3', className)}><Icon className="size-3.5" aria-hidden />{text}</span>
}

function EnginesStrip({ engines }: { engines: Engine[] }) {
  const main = engines.filter((e) => e.runs_on === 'server' || e.runs_on === 'desktop')
  const { hospitalAI } = useDeployment()
  return (
    <Panel title={hospitalAI ? 'Local AI engines' : 'AI engines'} icon={Cpu} color="scribe" action={<AiWhere hospital="No cloud" />}>
      <div className="-mx-5 divide-y divide-line border-y border-line">
        {main.map((e) => (
          <div key={e.id} className="flex items-center gap-3 px-5 py-2.5">
            <span className={clsx('size-2 shrink-0 rounded-full', e.status === 'busy' ? 'bg-[#f79009]' : e.status === 'down' ? 'bg-critical' : 'bg-[#12b76a]')} aria-hidden />
            <div className="min-w-0 flex-1 text-[13.5px] leading-tight">
              <div className="truncate font-medium">{e.name}</div>
              <div className="text-[12px] text-text3">{where(e.runs_on)} · <span className="tabular-nums">{e.done_today}</span> today</div>
            </div>
            <EngineChip status={e.status} queue={e.queue} />
          </div>
        ))}
      </div>
      <Link to="/admin/ai" className="mt-3 inline-flex items-center gap-1 text-[13px] font-medium text-cobalt-text hover:underline">System details <ArrowRight className="size-3.5" /></Link>
    </Panel>
  )
}
