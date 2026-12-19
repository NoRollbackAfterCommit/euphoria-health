import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, ArrowRight, CheckCircle2, CloudOff, Cpu, Inbox, LayoutGrid, Sparkles, UserCheck } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Async, Button, DarkPanel, EmptyState, ModuleHero, Panel, ProgressRing, Sparkline, Tabs } from '../../../components/ui'
import { Donut } from '../../../components/charts'
import { api } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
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

      {/* Seven module cards in their signature colours */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {h.modules.map((m, i) => <ModuleCard key={m.key} m={m} delay={i * 40} />)}
        {(() => {
          const cls = 'group relative overflow-hidden rounded-[18px] bg-midnight p-4 text-white animate-rise transition hover:-translate-y-0.5'
          const body = (
            <>
              <div className="pointer-events-none absolute -right-8 -top-8 size-28 rounded-full bg-aqua/25 blur-xl" />
              <div className="relative flex items-center gap-3">
                <span className="inline-flex size-11 items-center justify-center rounded-2xl bg-aqua/20 text-aqua"><Cpu className="size-6" /></span>
                <div className="font-heading text-[17px] leading-5">Local AI</div>
              </div>
              <div className="relative mt-4 flex items-end gap-2">
                <span className="font-heading text-[34px] leading-9">{h.engines.length}</span>
                <span className="mb-1 text-[13px] text-white/70">engines</span>
                <span className="ml-auto mb-1 inline-flex items-center gap-1 rounded-full bg-white/10 px-2 py-0.5 text-[12px]"><CloudOff className="size-3.5" />0 cloud calls</span>
              </div>
            </>
          )
          // Administrators open the Local AI page; everyone else sees the status only.
          return can('platform') ? <Link to="/admin/ai" className={cls}>{body}</Link> : <div className={cls}>{body}</div>
        })()}
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <QueuePanel counts={h.counts} />
        <div className="space-y-6">
          <EnginesStrip engines={h.engines} />
          <Panel title="Waiting by module" icon={Sparkles}>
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

function ModuleCard({ m, delay }: { m: Home['modules'][number]; delay: number }) {
  const t = moduleTheme[m.key]
  const I = moduleByKey[m.key].icon
  return (
    <Link to={moduleBase(m.key)} style={{ animationDelay: `${delay}ms` }}
      className={`group relative overflow-hidden rounded-[18px] bg-gradient-to-br ${t.gradient} p-4 text-white animate-rise transition hover:-translate-y-0.5 hover:shadow-[0_14px_30px_-14px_rgba(14,22,51,.5)]`}>
      <I className="pointer-events-none absolute -right-3 -bottom-4 size-24 text-white/15" strokeWidth={1.4} />
      <div className="relative flex items-center gap-3">
        <span className="inline-flex size-11 items-center justify-center rounded-2xl bg-white/25 backdrop-blur"><I className="size-6" strokeWidth={2} /></span>
        <div className="min-w-0 flex-1 font-heading text-[17px] leading-5">{m.name}</div>
        <ArrowRight className="size-4 opacity-0 transition group-hover:opacity-100" />
      </div>
      <div className="relative mt-4 flex items-end gap-2">
        <span className="font-heading text-[34px] leading-9">{m.waiting}</span>
        <span className="mb-1 text-[13px] text-white/85">waiting</span>
        {m.urgent > 0 && <span className="mb-1 inline-flex items-center gap-1 rounded-full bg-white px-2 py-0.5 text-[12px] font-semibold" style={{ color: '#c62839' }}><AlertTriangle className="size-3" />{m.urgent} urgent</span>}
        <span className="ml-auto"><Sparkline data={m.trend} color="#ffffff" width={72} height={30} /></span>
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
        <div className="space-y-2">
          {d.items.slice(0, 8).map((t) => (
            <div key={t.id} onClick={() => nav(`/tasks?id=${t.id}`)}
              className="flex cursor-pointer items-center gap-3 rounded-2xl border border-line bg-white px-3.5 py-3 transition hover:-translate-y-px hover:shadow-[0_8px_20px_-12px_rgba(14,22,51,.3)]">
              {t.priority === 'urgent' && <span className="-ml-3.5 h-10 w-1 rounded-r-full bg-critical" />}
              <ModuleIcon module={t.module} size={42} />
              <div className="min-w-0 flex-1">
                <div className="truncate font-semibold">{t.title}</div>
                <div className="truncate text-[13px] text-text3">{t.module_name} · {t.patient ?? t.place ?? '—'}</div>
              </div>
              <WaitChip t={t} />
              <Button size="sm" variant="secondary" className="hidden md:inline-flex" onClick={(e) => { e.stopPropagation(); nav(moduleBase(t.module)) }}>{t.next_step}</Button>
            </div>
          ))}
          {d.items.length > 8 && <Link to="/tasks" className="block pt-1 text-center text-[14px] font-semibold text-cobalt-text">See all {d.items.length}</Link>}
        </div>
      )}</Async>
    </Panel>
  )
}

function EnginesStrip({ engines }: { engines: Engine[] }) {
  const main = engines.filter((e) => e.runs_on === 'server' || e.runs_on === 'desktop')
  return (
    <DarkPanel>
      <div className="mb-4 flex items-center gap-2">
        <Cpu className="size-5 text-aqua" /><h2 className="flex-1 text-[17px]">Local AI engines</h2>
        <span className="inline-flex items-center gap-1 rounded-full bg-white/10 px-2.5 py-0.5 text-[12px]"><CloudOff className="size-3.5" />No cloud</span>
      </div>
      <div className="space-y-3">
        {main.map((e) => (
          <div key={e.id} className="flex items-center gap-3 rounded-2xl bg-white/[.06] p-2.5">
            <ProgressRing value={e.status === 'busy' ? 70 : 100} size={42} stroke={5} color={e.status === 'busy' ? '#F59E0B' : e.status === 'down' ? '#F43F5E' : '#22C55E'}
              label={<span className="text-[11px] text-white">{e.done_today}</span>} />
            <div className="min-w-0 flex-1 text-[13.5px] leading-tight">
              <div className="truncate font-semibold">{e.name}</div>
              <div className="text-white/60 text-[12px]">{where(e.runs_on)} · {e.done_today} today</div>
            </div>
            <EngineChip status={e.status} queue={e.queue} />
          </div>
        ))}
      </div>
      <Link to="/admin/ai" className="mt-4 inline-flex items-center gap-1 text-[14px] font-semibold text-aqua">System details <ArrowRight className="size-4" /></Link>
    </DarkPanel>
  )
}
