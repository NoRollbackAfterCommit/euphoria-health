import { useQuery } from '@tanstack/react-query'
import { Activity, AlertTriangle, ArrowRight, CalendarCheck, ListTodo, Phone, PersonStanding, Search, ShieldCheck, Users } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Avatar, Button, Card, Chip, EmptyState, Input, ModuleHero, Panel, ProgressRing, SampleDataChip, Sparkline, StatusChip } from '../../../components/ui'
import { api } from '../../../lib/api'
import { ago } from '../../../lib/format'
import { flagMeta, painColor, taskMeta } from '../lib'

export function Patients() {
  const nav = useNavigate()
  const [search, setSearch] = useState('')
  const [flag, setFlag] = useState('')
  const q = useQuery({ queryKey: ['physio', 'overview'], queryFn: () => api<any>('/physio/overview') })
  return (
    <Async q={q}>{(d) => {
      const pts = d.patients.filter((p: any) => (!flag || p.flag === flag) && (!search || p.name.toLowerCase().includes(search.toLowerCase())))
      return (
        <div className="space-y-5">
          <ModuleHero module="physio" icon={PersonStanding} title="Physio" subtitle="Home exercise programmes, measured on the patient's phone"
            stats={[{ label: 'Patients', value: d.stats.patients, icon: Users }, { label: 'Open tasks', value: d.stats.open_tasks, icon: ListTodo },
              { label: 'Sessions this week', value: `${d.stats.sessions_week}/${d.stats.planned_week}`, icon: CalendarCheck }, { label: 'High pain', value: d.stats.high_pain, icon: AlertTriangle }]}
            actions={<Button variant="secondary" icon={ShieldCheck} onClick={() => nav('/physio/settings')}>What stays on the phone</Button>} />

          <Panel title="Needs a person now" icon={ListTodo} color="physio" action={<Button variant="ghost" size="sm" onClick={() => nav('/physio/tasks')}>See all tasks<ArrowRight className="size-4" /></Button>}>
            {d.tasks.length === 0 ? <EmptyState icon={ShieldCheck} color="physio" title="No tasks open" /> : (
              <div className="grid gap-3 md:grid-cols-3">
                {d.tasks.map((t: any) => {
                  const m = taskMeta(t.kind)
                  return (
                    <Card key={t.id} className="relative overflow-hidden p-4">
                      <div className="absolute inset-x-0 top-0 h-1.5" style={{ background: m.hex }} />
                      <div className="flex items-center gap-3">
                        <span className="inline-flex size-11 items-center justify-center rounded-2xl text-white" style={{ background: m.hex }}><m.icon className="size-5" /></span>
                        <div className="min-w-0 flex-1"><div className="font-semibold truncate">{t.patient}</div><div className="text-[13px] text-text3 truncate">{t.detail}</div></div>
                      </div>
                      <div className="mt-3 flex items-center gap-2">
                        <StatusChip status={m.status} icon={m.icon}>{m.label}</StatusChip>
                        <span className="text-[12.5px] text-text3">{ago(t.created_at)}</span>
                      </div>
                      <div className="mt-3 flex gap-2">
                        <Button size="sm" className="flex-1 bg-physio-500 hover:bg-physio-700 shadow-none" onClick={() => nav(`/physio/patients/${t.patient_id}`)}>Review progress</Button>
                        {t.subject_table === 'physio.session' && <Button size="sm" variant="secondary" icon={Activity} onClick={() => nav(`/physio/sessions/${t.subject_id}`)}>Session</Button>}
                        <a href={`tel:${t.phone}`}><Button size="sm" variant="secondary" icon={Phone} aria-label="Call patient" /></a>
                      </div>
                    </Card>
                  )
                })}
              </div>
            )}
          </Panel>

          <div className="space-y-3">
            {/* Heading and sample-data chip stay together on one line; search on the right, filters below */}
            <div className="flex items-center gap-3">
              <h2 className="text-[18px]">Patients</h2><SampleDataChip />
              <div className="relative ml-auto w-64"><Search className="absolute left-3 top-3 size-4 text-text3" /><Input className="pl-9" placeholder="Find a patient" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Chip color="physio" active={!flag} onClick={() => setFlag('')}>All</Chip>
              {Object.entries(flagMeta).map(([k, m]) => <Chip key={k} color="physio" icon={m.icon} active={flag === k} onClick={() => setFlag(k)}>{m.label}</Chip>)}
            </div>
          </div>
          {pts.length === 0 && <EmptyState icon={Search} color="physio" title="No patients match" hint="Clear the search or the filter." />}
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {pts.map((p: any) => {
              const m = taskMeta(p.flag)
              const last = p.rom_trend[p.rom_trend.length - 1]
              return (
                <Card key={p.programme_id} className="cursor-pointer p-4 transition hover:-translate-y-0.5 hover:shadow-[0_10px_24px_-14px_rgba(14,22,51,.4)]" onClick={() => nav(`/physio/patients/${p.patient_id}`)}>
                  <div className="flex items-center gap-3">
                    <Avatar name={p.name} size={44} />
                    <div className="min-w-0 flex-1"><div className="font-heading text-[17px] truncate">{p.name}</div><div className="text-[13px] text-text3 truncate">{p.condition}</div></div>
                    <StatusChip status={m.status} icon={m.icon}>{m.label}</StatusChip>
                  </div>
                  <div className="mt-4 flex items-center gap-4">
                    <ProgressRing value={p.sessions_done} max={Math.max(1, p.sessions_planned)} size={58} stroke={6} color="#22C55E" label={`${p.sessions_done}/${p.sessions_planned}`} />
                    <div className="min-w-0 flex-1">
                      <div className="text-[12px] text-text3 truncate">{p.exercise ?? 'No exercise'}</div>
                      <div className="flex items-end gap-2"><span className="font-heading text-[24px] leading-7">{last != null ? `${Math.round(last)}°` : '—'}</span><span className="pb-0.5 text-[12.5px] text-text3">target {p.target_angle != null ? `${Math.round(p.target_angle)}°` : '—'}</span></div>
                    </div>
                    <Sparkline data={p.rom_trend.length > 1 ? p.rom_trend : [0, 0]} color={p.flag === 'range_drop' ? '#F59E0B' : '#22C55E'} width={96} height={40} />
                  </div>
                  <div className="mt-3 flex items-center gap-2 border-t border-line pt-3 text-[12.5px] text-text3">
                    <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-full" style={{ background: painColor(p.last_pain) }} />Pain {p.last_pain ?? '—'}/10</span>
                    <span className="ml-auto">{p.last_session_at ? `Last session ${ago(p.last_session_at)}` : 'No sessions yet'}</span>
                  </div>
                </Card>
              )
            })}
          </div>
        </div>
      )
    }}</Async>
  )
}
