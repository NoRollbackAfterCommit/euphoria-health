import { useQuery } from '@tanstack/react-query'
import { BatteryLow, Clock, House, MapPin, PhoneCall, Siren, WifiOff } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Avatar, Card, Chip, EmptyState, ModuleHero, SampleDataChip, clsx } from '../../../components/ui'
import { api } from '../../../lib/api'
import { ago, fmtTime } from '../../../lib/format'
import { HomeStateChip, Notice, alertKind, homeStateMeta, room, roomKind, stateMeta, type HomeState } from '../lib'

export function Homes() {
  const nav = useNavigate()
  const [state, setState] = useState<string>('')
  const q = useQuery({ queryKey: ['eldercare', 'homes'], queryFn: () => api<any>('/eldercare/homes'), refetchInterval: 30000 })
  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => {
        const items = d.items.filter((h: any) => !state || h.state === state)
        const open = (h: any) => nav(h.state === 'alert' && h.open_alert ? `/eldercare/alerts/${h.open_alert.id}` : h.state === 'installing' ? `/eldercare/homes/${h.id}/install` : `/eldercare/homes/${h.id}`)
        return (
          <>
            <ModuleHero module="eldercare" icon={House} title="Homes" subtitle="Every home, worst first" actions={<SampleDataChip />}
              stats={[
                { label: 'Homes', value: d.items.length, icon: House },
                { label: 'Alerts open', value: d.counts.alert, icon: Siren },
                { label: 'Check in', value: d.counts.check_in, icon: PhoneCall },
                { label: 'Offline', value: d.counts.offline, icon: WifiOff },
              ]} />
            <div className="flex flex-wrap items-center gap-2">
              <Chip color="eldercare" active={!state} onClick={() => setState('')}>All {d.items.length}</Chip>
              {(Object.keys(homeStateMeta) as HomeState[]).filter((k) => d.counts[k]).map((k) => (
                <Chip key={k} color="eldercare" icon={homeStateMeta[k].icon} active={state === k} onClick={() => setState(k)}>{homeStateMeta[k].label} {d.counts[k]}</Chip>
              ))}
            </div>
            {!items.length ? <Card><EmptyState icon={House} color="eldercare" title="No homes in this group" /></Card> : (
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {items.map((h: any) => <HomeCard key={h.id} h={h} onClick={() => open(h)} />)}
              </div>
            )}
            <Notice text={d.notice} />
          </>
        )
      }}</Async>
    </div>
  )
}

function HomeCard({ h, onClick }: { h: any; onClick: () => void }) {
  const m = stateMeta(h.state)
  const k = h.open_alert ? alertKind(h.open_alert.kind) : null
  const r = h.last_activity?.room ? room(roomKind(h.last_activity.room)) : null
  return (
    <Card onClick={onClick} className={clsx('cursor-pointer overflow-hidden transition hover:-translate-y-0.5 hover:shadow-[0_12px_28px_-14px_rgba(14,22,51,.35)]', h.state === 'alert' && 'ring-2 ring-[#F43F5E]/40')}>
      <div className="flex items-center gap-3 px-4 py-3" style={{ background: m.tint }}>
        <span className={clsx('inline-flex size-10 items-center justify-center rounded-xl text-white', h.state === 'alert' && 'animate-pulse')} style={{ background: m.hex }}><m.icon className="size-5" /></span>
        <div className="min-w-0 flex-1 font-heading text-[15px]" style={{ color: m.hex }}>{k ? k.label : m.label}</div>
        <HomeStateChip state={h.state} />
      </div>
      <div className="space-y-3 p-4">
        <div className="flex items-center gap-3">
          <Avatar name={h.resident} size={42} />
          <div className="min-w-0 flex-1">
            <div className="truncate font-semibold text-[16px]">{h.resident}{h.age ? <span className="font-normal text-text3"> · {h.age} y</span> : null}</div>
            <div className="flex items-center gap-1 truncate text-[13px] text-text3"><MapPin className="size-3.5 shrink-0" />{h.address_line}</div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[13px]">
          {h.last_activity && r && (
            <span className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium" style={{ background: r.tint, color: r.hex }}>
              <r.icon className="size-3.5" />{h.last_activity.room} · {ago(h.last_activity.at)}
            </span>
          )}
          {h.state === 'paused' && h.pause && <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F1ECFF] px-2.5 py-1 font-medium text-[#6D28D9]"><Clock className="size-3.5" />Until {fmtTime(h.pause.ends_at)}</span>}
          {h.state === 'learning' && h.learning_day != null && <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E0F4FE] px-2.5 py-1 font-medium text-[#0369A1]">Day {h.learning_day} of 14</span>}
          {h.sensors.low > 0 && <span className="inline-flex items-center gap-1 rounded-full bg-watch-bg px-2.5 py-1 font-medium text-watch"><BatteryLow className="size-3.5" />{h.sensors.low} low battery</span>}
          {h.sensors.offline > 0 && <span className="inline-flex items-center gap-1 rounded-full bg-critical-bg px-2.5 py-1 font-medium text-critical"><WifiOff className="size-3.5" />{h.sensors.offline} offline</span>}
        </div>
        {h.sensors.total > 0 && (
          <div className="flex items-center gap-1">
            {Array.from({ length: h.sensors.total }).map((_, i) => (
              <span key={i} className="h-1.5 flex-1 rounded-full" style={{ background: i < h.sensors.offline ? '#F43F5E' : i < h.sensors.offline + h.sensors.low ? '#F59E0B' : '#22C55E' }} />
            ))}
          </div>
        )}
      </div>
    </Card>
  )
}
