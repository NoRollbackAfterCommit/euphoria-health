import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, BedDouble, Coffee, GraduationCap, Moon, Save, SlidersHorizontal, Sunrise, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Async, Button, Card, Panel, ProgressRing, StatusChip, Tabs } from '../../../components/ui'
import { BarsChart } from '../../../components/charts'
import { api, put } from '../../../lib/api'
import { HomeHeader, hhmm } from '../lib'
import type { Routine as RoutineData } from '../types'

export function Routine() {
  const { hid } = useParams()
  const qc = useQueryClient()
  const key = ['eldercare', 'routine', hid]
  const [sens, setSens] = useState<string | null>(null)
  const q = useQuery({ queryKey: key, queryFn: () => api<RoutineData>(`/eldercare/homes/${hid}/routine`) })
  const save = useMutation({ mutationFn: (b: { sensitivity: string }) => put<RoutineData>(`/eldercare/homes/${hid}/routine`, b), onSuccess: (d) => { qc.setQueryData(key, d); setSens(null) } })
  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => {
        const b: Partial<NonNullable<RoutineData['baseline']>> = d.baseline ?? {}
        const curve = d.activity_curve.map((n, h) => ({ hour: `${h}`, n }))
        const cur = sens ?? d.sensitivity
        return (
          <>
            <HomeHeader home={d.home} />
            {d.learning && (
              <Card className="flex flex-wrap items-center gap-4 bg-[#F0F9FF] px-5 py-4">
                <ProgressRing value={d.learning_day ?? 0} max={d.learning_days} color="#0EA5E9" size={64} label={<span className="font-heading text-[15px]">{d.learning_day}/{d.learning_days}</span>} />
                <div className="flex-1"><div className="flex items-center gap-2 font-heading text-[17px]"><GraduationCap className="size-5 text-[#0EA5E9]" />Learning the routine: day {d.learning_day} of {d.learning_days}</div><div className="text-[14px] text-text2">Only falls and the help button raise alerts until then.</div></div>
              </Card>
            )}
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <Tile icon={Sunrise} hex="#F59E0B" label="Usually up" value={b.usual_wake ? hhmm(b.usual_wake) : 'Learning'} />
              <Tile icon={Moon} hex="#6366F1" label="Usually asleep" value={b.usual_sleep ? hhmm(b.usual_sleep) : 'Learning'} />
              <Tile icon={BedDouble} hex="#8B5CF6" label="Sleep, 2 weeks" value={d.averages?.sleep ? `${d.averages.sleep} h` : '—'} />
              <Tile icon={Activity} hex="#22C55E" label="Active, 2 weeks" value={d.averages?.active ? `${Math.round(d.averages.active / 6) / 10} h` : '—'} />
            </div>
            <div className="grid gap-5 xl:grid-cols-[1.3fr_1fr]">
              <Panel title="A usual day: movement by hour" icon={Activity} color="eldercare">
                <BarsChart data={curve} x="hour" series={[{ key: 'n', label: 'Movements', color: '#0EA5E9' }]} height={300} />
                {(b.quiet_periods ?? []).length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {b.quiet_periods!.map((p) => <span key={p.from} className="inline-flex items-center gap-1.5 rounded-full bg-[#F1ECFF] px-3 py-1 text-[13px] font-medium text-[#6D28D9]"><Coffee className="size-3.5" />{p.label} {p.from}–{p.to}</span>)}
                  </div>
                )}
              </Panel>
              <Panel title="Limits" icon={SlidersHorizontal} color="eldercare">
                <div className="space-y-2">
                  {d.limits.map((l) => (
                    <div key={l.key} className="flex items-center gap-3 rounded-xl bg-mist px-3 py-2.5">
                      <div className="min-w-0 flex-1 text-[14px] font-medium">{l.label}</div>
                      <span className="rounded-lg bg-white px-2.5 py-1 font-mono text-[13px] font-semibold">{l.value}{l.unit ? ` ${l.unit}` : ''}</span>
                      <StatusChip status={l.leads_to === 'alert' ? 'critical' : 'watch'}>{l.leads_to === 'alert' ? 'Alert' : 'Check in'}</StatusChip>
                    </div>
                  ))}
                </div>
                <div className="mt-5">
                  <div className="mb-2 text-[14px] font-medium">How quickly to raise a check-in</div>
                  <Tabs color="eldercare" value={cur} onChange={setSens} items={[{ value: 'low', label: 'Slower' }, { value: 'normal', label: 'Usual' }, { value: 'high', label: 'Sooner' }]} />
                </div>
                <div className="mt-4 flex justify-end">
                  <Button icon={Save} disabled={cur === d.sensitivity} loading={save.isPending} onClick={() => save.mutate({ sensitivity: cur })}>Save limits</Button>
                </div>
              </Panel>
            </div>
          </>
        )
      }}</Async>
    </div>
  )
}

function Tile({ icon: Icon, hex, label, value }: { icon: LucideIcon; hex: string; label: string; value: string }) {
  return (
    <Card className="flex items-center gap-3 p-4">
      <span className="inline-flex size-12 items-center justify-center rounded-2xl text-white" style={{ background: `linear-gradient(135deg, ${hex}, ${hex}bb)` }}><Icon className="size-6" /></span>
      <div><div className="text-[13px] text-text3">{label}</div><div className="font-heading text-[22px]">{value}</div></div>
    </Card>
  )
}
