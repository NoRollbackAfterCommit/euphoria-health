import { useQuery } from '@tanstack/react-query'
import { Activity, ArrowRight, BedDouble, Clock, Footprints, LayoutGrid, Pill, Router, Siren, Sun, type LucideIcon } from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import { Async, Button, Card, Panel, StatusChip, clsx, type Status } from '../../../components/ui'
import { api } from '../../../lib/api'
import { ago, fmtTime } from '../../../lib/format'
import { HomeHeader, Notice, alertKind, room, sensor, sensorStatus } from '../lib'
import type { HomeToday as HomeTodayData } from '../types'

const AREAS: Record<string, string> = { bedroom: 'bed', bathroom: 'bath', kitchen: 'kit', living: 'liv', entrance: 'ent' }

export function HomeToday() {
  const { hid } = useParams()
  const nav = useNavigate()
  const q = useQuery({ queryKey: ['eldercare', 'home', hid], queryFn: () => api<HomeTodayData>(`/eldercare/homes/${hid}`), refetchInterval: 30000 })
  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => (
        <>
          <HomeHeader home={d} />
          {d.open_alert && d.state === 'alert' && (
            <Card className="flex flex-wrap items-center gap-3 border-[#D92D20]/40 bg-critical-bg px-5 py-4">
              <span className="inline-flex size-11 animate-pulse items-center justify-center rounded-lg bg-critical-bg text-critical"><Siren className="size-[18px]" /></span>
              <div className="flex-1"><div className="text-[15px] font-semibold text-critical">{alertKind(d.open_alert.kind).label}</div><div className="text-[13.5px] text-text2">Raised {ago(d.open_alert.raised_at)}</div></div>
              <Button variant="danger" icon={ArrowRight} onClick={() => nav(`/eldercare/alerts/${d.open_alert!.id}`)}>Open the alert</Button>
            </Card>
          )}
          <div className="grid gap-5 xl:grid-cols-[1fr_340px]">
            <div className="min-w-0 space-y-5">
            <Panel title="The home right now" icon={LayoutGrid} color="eldercare" action={<span className="text-[13px] text-text3">No cameras. Sensors only.</span>}>
              <FloorPlan rooms={d.rooms} lastRoom={d.last_activity?.room} now={q.dataUpdatedAt} />
              <div className="mt-4 flex flex-wrap gap-4 text-[13px] text-text2">
                {[['#17A05D', 'Working'], ['#D48806', 'Low battery'], ['#D92D20', 'Offline']].map(([c, l]) => <span key={l} className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-full" style={{ background: c }} />{l}</span>)}
                <span className="inline-flex items-center gap-1.5"><Footprints className="size-3.5 text-eldercare-700" />Last movement</span>
              </div>
            </Panel>
              <Panel title="Today, hour by hour" icon={Clock} color="eldercare">
            <DayTimeline rows={d.timeline} nowHour={d.now_hour} />
          </Panel>
            </div>
            <div className="space-y-5">
              <Panel title="Home box" icon={Router} color="eldercare">
                {d.box ? (
                  <div className="space-y-2 text-[14px]">
                    <div className="flex items-center gap-2"><StatusChip status={d.box.status === 'online' ? 'good' : 'critical'}>{d.box.status === 'online' ? 'Online' : 'Offline'}</StatusChip><span className="text-text3">seen {ago(d.box.last_seen_at)}</span></div>
                    <div className="text-text2">{d.box.serial_no} · v{d.box.firmware}</div>
                  </div>
                ) : <div className="text-text3 text-[14px]">No box yet</div>}
              </Panel>
              <Panel title="Medicines today" icon={Pill} color="eldercare">
                <div className="space-y-2">
                  {d.reminders.map((r) => {
                    const st = r.status === 'taken' ? { s: 'good', l: 'Taken' } : r.status === 'missed' ? { s: 'critical', l: 'Missed' } : { s: 'info', l: 'Due' }
                    return (
                      <div key={r.id} className="flex items-center gap-3 rounded-lg bg-mist px-3 py-2">
                        <span className="inline-flex size-8 items-center justify-center rounded-lg bg-white text-[#3A7CC0]"><Pill className="size-4" /></span>
                        <div className="min-w-0 flex-1"><div className="truncate text-[14px] font-medium">{r.label}</div><div className="text-[12.5px] text-text3">{r.time_of_day.slice(0, 5)}</div></div>
                        <StatusChip status={st.s as Status}>{st.l}</StatusChip>
                      </div>
                    )
                  })}
                  {!d.reminders.length && <div className="text-text3 text-[14px]">No reminders set</div>}
                </div>
              </Panel>
              {d.yesterday && (
                <Panel title="Yesterday" icon={Sun} color="eldercare">
                  <div className="grid grid-cols-3 gap-2 text-center">
                    <Mini icon={BedDouble} value={`${d.yesterday.sleep_hours} h`} label="Sleep" hex="#7A5AC8" />
                    <Mini icon={Activity} value={`${Math.round((d.yesterday.active_minutes ?? 0) / 60 * 10) / 10} h`} label="Active" hex="#17A05D" />
                    <Mini icon={Pill} value={`${d.yesterday.reminders_taken}/${(d.yesterday.reminders_taken ?? 0) + (d.yesterday.reminders_missed ?? 0)}`} label="Medicines" hex="#3A7CC0" />
                  </div>
                  <p className="mt-3 text-[13.5px] text-text2">{d.yesterday.summary_en}</p>
                </Panel>
              )}
            </div>
          </div>
          <Notice text={d.notice} />
        </>
      )}</Async>
    </div>
  )
}

function Mini({ icon: Icon, value, label, hex }: { icon: LucideIcon; value: string; label: string; hex: string }) {
  return (
    <div className="rounded-lg p-2.5" style={{ background: `${hex}14` }}>
      <Icon className="mx-auto size-5" style={{ color: hex }} />
      <div className="mt-1 text-[15px] font-semibold">{value}</div>
      <div className="text-[12px] text-text3">{label}</div>
    </div>
  )
}

function FloorPlan({ rooms, lastRoom, now }: { rooms: HomeTodayData['rooms']; lastRoom?: string | null; now: number }) {
  const used = new Set<string>()
  const placed = rooms.map((r) => {
    const a = AREAS[r.kind]
    if (a && !used.has(a)) { used.add(a); return { ...r, area: a } }
    return { ...r, area: undefined }
  })
  return (
    <div className="rounded-lg border-[3px] border-[#CBD5E1] bg-[#F8FAFC] p-2">
      <div className="grid gap-2" style={{ gridTemplateAreas: '"bed bath kit" "liv liv ent"', gridTemplateColumns: '1.2fr 0.9fr 1fr', gridAutoRows: 'minmax(150px, auto)' }}>
        {placed.map((r) => {
          const m = room(r.kind)
          const recent = r.last_activity && now - new Date(r.last_activity).getTime() < 30 * 60000
          const here = r.name === lastRoom
          return (
            <div key={r.id} className={clsx('relative rounded-lg border-2 p-3', here ? 'border-eldercare-500' : 'border-transparent')} style={{ gridArea: r.area, background: m.tint }}>
              <div className="flex items-center gap-2">
                <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: m.hex }}><m.icon className="size-[18px]" /></span>
                <div className="min-w-0">
                  <div className="truncate font-semibold text-[14.5px]">{r.name}</div>
                  <div className="text-[12px] text-text3">{r.last_activity ? ago(r.last_activity) : 'Quiet today'}</div>
                </div>
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                {here && <span className="inline-flex items-center gap-1 rounded-md bg-eldercare-500 px-2 py-1 text-[12px] font-semibold text-white"><Footprints className="size-3.5" />Here {fmtTime(r.last_activity)}</span>}
                {r.sensors.map((s) => {
                  const st = sensorStatus(s.status)
                  const k = sensor(s.kind)
                  return (
                    <span key={s.id} title={`${k.label}: ${st.label}`} className="inline-flex items-center gap-1.5 rounded-md bg-white px-2 py-1 text-[12px] font-medium shadow-sm">
                      <span className="relative inline-flex size-2.5">
                        {recent && s.status === 'ok' && <span className="absolute inset-0 animate-ping rounded-full opacity-60" style={{ background: st.hex }} />}
                        <span className="relative size-2.5 rounded-full" style={{ background: st.hex }} />
                      </span>
                      <k.icon className="size-3.5 text-text2" />{k.label}
                    </span>
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

function DayTimeline({ rows, nowHour }: { rows: HomeTodayData['timeline']; nowHour: number }) {
  const max = Math.max(1, ...rows.flatMap((r) => r.hours))
  return (
    <div className="overflow-x-auto">
      <div className="min-w-[720px]">
        <div className="grid items-center gap-1" style={{ gridTemplateColumns: '130px repeat(24, 1fr)' }}>
          <div />
          {Array.from({ length: 24 }).map((_, h) => <div key={h} className={clsx('text-center text-[11px]', h === nowHour ? 'font-semibold text-eldercare-700' : 'text-text3')}>{h % 3 === 0 || h === nowHour ? h : ''}</div>)}
          {rows.map((r) => {
            const m = room(r.kind)
            return [
              <div key={r.room} className="flex items-center gap-1.5 truncate text-[13px] font-medium"><m.icon className="size-4 shrink-0" style={{ color: m.hex }} />{r.room}</div>,
              ...r.hours.map((n: number, h: number) => (
                <div key={r.room + h} title={`${r.room} ${h}:00 — ${n} movements`}
                  className={clsx('h-7 rounded-md', h > nowHour && 'bg-[repeating-linear-gradient(45deg,#F1F5F9,#F1F5F9_4px,#fff_4px,#fff_8px)]', h === nowHour && 'ring-2 ring-eldercare-500/50')}
                  style={h <= nowHour ? { background: n ? m.hex : '#EEF2F7', opacity: n ? 0.35 + 0.65 * (n / max) : 1 } : undefined} />
              )),
            ]
          })}
        </div>
        <div className="mt-3 flex flex-wrap gap-4 text-[12.5px] text-text2">
          <span className="inline-flex items-center gap-1.5"><span className="h-3 w-6 rounded bg-[#EEF2F7]" />No movement</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-3 w-6 rounded bg-[#3A7CC0]/40" />Some</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-3 w-6 rounded bg-[#3A7CC0]" />A lot</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-3 w-6 rounded bg-[repeating-linear-gradient(45deg,#F1F5F9,#F1F5F9_4px,#fff_4px,#fff_8px)] border border-line" />Later today</span>
        </div>
      </div>
    </div>
  )
}
