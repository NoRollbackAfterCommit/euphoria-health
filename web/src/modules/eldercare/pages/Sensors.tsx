import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BatteryLow, CalendarPlus, MessageSquare, RefreshCw, Router, Signal, WifiOff, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Async, Button, Card, Panel, ProgressBar, StatusChip, MetaChip, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { ago } from '../../../lib/format'
import { HomeHeader, sensor, sensorStatus } from '../lib'
import type { Sensors as SensorsData } from '../types'

export function Sensors() {
  const { hid } = useParams()
  const qc = useQueryClient()
  const key = ['eldercare', 'sensors', hid]
  const [booked, setBooked] = useState(false)
  const q = useQuery({ queryKey: key, queryFn: () => api<SensorsData>(`/eldercare/homes/${hid}/sensors`) })
  const check = useMutation({ mutationFn: () => post<SensorsData>(`/eldercare/homes/${hid}/sensors/check`, {}), onSuccess: (d) => qc.setQueryData(key, d) })
  const visit = useMutation({ mutationFn: () => post(`/eldercare/homes/${hid}/installer-visit`, {}), onSuccess: () => setBooked(true) })
  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => {
        const off = d.sensors.filter((s) => s.status === 'offline')
        const low = d.sensors.filter((s) => s.status === 'low_battery')
        const boxOn = d.box?.status === 'online'
        return (
          <>
            <HomeHeader home={d.home} />
            <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
              <Panel title="Sensors" icon={Signal} color="eldercare" action={<Button size="sm" variant="secondary" icon={RefreshCw} loading={check.isPending} onClick={() => check.mutate()}>Check all now</Button>}>
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {d.sensors.map((s) => {
                    const k = sensor(s.kind)
                    const st = sensorStatus(s.status)
                    const bat = s.battery_pct ?? 0
                    return (
                      <div key={s.id} className="rounded-lg border-2 p-3" style={{ borderColor: s.status === 'ok' ? '#E4E7EC' : `${st.hex}88` }}>
                        <div className="flex items-center gap-2.5">
                          <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: st.hex }}><k.icon className="size-[18px]" /></span>
                          <div className="min-w-0 flex-1"><div className="truncate font-semibold text-[14.5px]">{k.label}</div><div className="truncate text-[12.5px] text-text3">{s.room ?? 'Home'} · {s.serial_no}</div></div>
                        </div>
                        <div className="mt-3 space-y-2 text-[12.5px]">
                          <div className="flex items-center gap-2"><BatteryLow className="size-3.5 text-text3" /><ProgressBar value={bat} color={bat < 25 ? '#D48806' : '#17A05D'} /><span className="w-11 text-right font-medium">{s.battery_pct != null ? `${s.battery_pct}%` : "Mains"}</span></div>
                          <div className="flex items-center gap-2"><Signal className="size-3.5 text-text3" /><Bars pct={s.signal_pct ?? 0} /><span className="ml-auto text-text3">seen {ago(s.last_seen_at)}</span></div>
                        </div>
                        <div className="mt-3"><MetaChip m={st} /></div>
                      </div>
                    )
                  })}
                </div>
              </Panel>
              <div className="space-y-5">
                <Card className="overflow-hidden">
                  <div className="flex items-center gap-3 border-b border-line p-4">
                    <span className={clsx('inline-flex size-9 items-center justify-center rounded-lg', boxOn ? 'bg-eldercare-100 text-eldercare-700' : 'bg-mist text-text3')}><Router className="size-[18px]" /></span>
                    <div className="flex-1"><div className="text-[15px] font-semibold">Home box</div><div className="text-[13px] text-text3">{d.box?.serial_no ?? '—'} · v{d.box?.firmware ?? '—'}</div></div>
                  </div>
                  <div className="space-y-2 p-4 text-[14px]">
                    <div className="flex items-center justify-between"><span className="text-text2">Status</span><StatusChip status={boxOn ? 'good' : 'critical'} icon={boxOn ? Router : WifiOff}>{boxOn ? 'Online' : 'Offline'}</StatusChip></div>
                    <div className="flex items-center justify-between"><span className="text-text2">Last seen</span><b>{ago(d.box?.last_seen_at)}</b></div>
                    <div className="flex items-center justify-between"><span className="text-text2">SIM</span><b>{d.box?.sim_number ?? '—'}</b></div>
                    <div className="flex items-start gap-2 rounded-lg bg-[#F5F8FC] p-2.5 text-[13px] text-[#075985]"><MessageSquare className="mt-0.5 size-4 shrink-0" />If the internet drops, alerts go by SMS from the box.</div>
                  </div>
                </Card>
                {(off.length > 0 || !boxOn) && <HelpCard title="Sensor offline" icon={WifiOff} hex="#D92D20" steps={d.offline_steps} />}
                {low.length > 0 && <HelpCard title="Change the battery" icon={BatteryLow} hex="#D48806" steps={d.battery_steps} />}
                <Button className="w-full" variant={booked ? 'success' : 'primary'} icon={CalendarPlus} loading={visit.isPending} disabled={booked} onClick={() => visit.mutate()}>{booked ? 'Installer visit booked' : 'Book an installer visit'}</Button>
              </div>
            </div>
          </>
        )
      }}</Async>
    </div>
  )
}

function Bars({ pct }: { pct: number }) {
  return (
    <span className="inline-flex items-end gap-0.5">
      {[1, 2, 3, 4].map((i) => <span key={i} className="w-1.5 rounded-sm" style={{ height: 4 + i * 3, background: pct >= i * 25 - 10 ? '#3A7CC0' : '#E4E7EC' }} />)}
    </span>
  )
}

function HelpCard({ title, icon: Icon, hex, steps }: { title: string; icon: LucideIcon; hex: string; steps: string[] }) {
  return (
    <Card className="p-4">
      <div className="mb-3 flex items-center gap-2"><span className="inline-flex size-8 items-center justify-center rounded-lg border border-line bg-white" style={{ color: hex }}><Icon className="size-4" /></span><span className="font-semibold text-[15px]">{title}</span></div>
      <ol className="space-y-2">
        {steps.map((s, i) => <li key={s} className="flex items-start gap-2 text-[13.5px]"><span className="inline-flex size-5 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold text-white" style={{ background: hex }}>{i + 1}</span>{s}</li>)}
      </ol>
    </Card>
  )
}
