import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, CheckCircle2, FileCheck2, House, Link2, Radar, Users, Wrench, X, type LucideIcon } from 'lucide-react'
import { Navigate, useParams } from 'react-router-dom'
import { Async, BackLink, Button, Card, EmptyState, PageTitle, Panel, SampleDataChip, StatusChip, Steps, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtDateTime } from '../../../lib/format'
import { room, sensor, homesQuery } from '../lib'
import type { Install as InstallData } from '../types'

const STEP_ICON: Record<string, LucideIcon> = { rooms: House, pair_sensors: Link2, test_sensors: Radar, consent: FileCheck2, contacts: Users }

/** Tab entry: go to the home being installed now. */
export function InstallPicker() {
  const q = useQuery(homesQuery)
  return (
    <Async q={q}>{(d) => {
      const h = d.items.find((x) => x.state === 'installing')
      return h ? <Navigate to={`/eldercare/homes/${h.id}/install`} replace /> : (
        <Card><EmptyState icon={Wrench} color="eldercare" title="No home being installed" hint="New homes appear here when a visit is booked." /></Card>
      )
    }}</Async>
  )
}

export function Install() {
  const { hid } = useParams()
  const qc = useQueryClient()
  const key = ['eldercare', 'install', hid]
  const q = useQuery({ queryKey: key, queryFn: () => api<InstallData>(`/eldercare/homes/${hid}/install`) })
  const onOk = (d: InstallData) => { qc.setQueryData(key, d); qc.invalidateQueries({ queryKey: ['eldercare', 'homes'] }) }
  const step = useMutation({ mutationFn: (k: string) => post<InstallData>(`/eldercare/homes/${hid}/install/${k}`, {}), onSuccess: onOk })
  const test = useMutation({ mutationFn: (b: { id: string; passed: boolean }) => post<InstallData>(`/eldercare/sensors/${b.id}/test`, { passed: b.passed }), onSuccess: onOk })
  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => {
        const passed = d.sensors.filter((s) => s.passed).length
        const allDone = d.current >= d.steps.length
        return (
          <>
            <BackLink to="/eldercare" label="homes" />
            <PageTitle title={`Install: ${d.home.resident}`} subtitle={d.home.address_line} actions={<SampleDataChip />} />
            <Card className="p-5"><Steps steps={d.steps.map((s) => s.label)} current={d.current} color="eldercare" /></Card>
            {allDone && (
              <Card className="flex items-center gap-3 bg-good-bg px-5 py-4"><CheckCircle2 className="size-6 text-good" /><div className="text-[14px]"><b>Installed.</b> The home is now learning the daily routine for 14 days.</div></Card>
            )}
            <div className="grid items-start gap-4 lg:grid-cols-2">
              {d.steps.map((s, i: number) => {
                const Icon = STEP_ICON[s.key] ?? Wrench
                const isNow = i === d.current
                const done = s.status === 'done'
                const blocked = s.key === 'test_sensors' && !d.all_passed
                return (
                  <Panel key={s.key} color="eldercare" className={clsx(isNow && 'ring-2 ring-eldercare-500/40')}
                    title={<span className="flex items-center gap-2">{i + 1}. {s.label}</span>} icon={Icon}
                    action={done ? <StatusChip status="good">Done</StatusChip> : isNow ? <StatusChip status="info">Now</StatusChip> : <StatusChip status="neutral">To do</StatusChip>}>
                    {s.key === 'rooms' && (
                      <div className="flex flex-wrap gap-2">
                        {d.rooms.map((r) => { const m = room(r.kind); return <span key={r.id} className="inline-flex items-center gap-1.5 rounded-md px-2 py-1.5 text-[13.5px] font-medium" style={{ background: m.tint, color: m.hex }}><m.icon className="size-4" />{r.name}</span> })}
                      </div>
                    )}
                    {s.key === 'pair_sensors' && (
                      <div className="grid grid-cols-2 gap-2">
                        {d.sensors.map((x) => { const k = sensor(x.kind); return <div key={x.id} className="flex items-center gap-2 rounded-lg bg-mist px-2.5 py-2 text-[13px]"><k.icon className="size-4 text-[#3A7CC0]" /><span className="truncate">{k.label} · {x.room}</span><Link2 className="ml-auto size-3.5 text-good" /></div> })}
                      </div>
                    )}
                    {s.key === 'test_sensors' && (
                      <div className="space-y-2">
                        <div className="mb-1 flex items-center gap-2 text-[13.5px] text-text2"><span className="text-[19px] font-semibold leading-7 text-midnight">{passed}/{d.sensors.length}</span> passed</div>
                        {d.sensors.map((x) => {
                          const k = sensor(x.kind)
                          const next = x.id === d.next_test
                          return (
                            <div key={x.id} className={clsx('flex items-center gap-3 rounded-lg border-2 px-3 py-2', next ? 'border-eldercare-500 bg-[#F5F8FC]' : 'border-line')}>
                              <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: x.passed ? '#17A05D' : x.passed === false ? '#D92D20' : '#94A3B8' }}><k.icon className="size-[18px]" /></span>
                              <div className="min-w-0 flex-1"><div className="truncate text-[14px] font-medium">{k.label} · {x.room}</div><div className="text-[12px] text-text3">{x.serial_no}</div></div>
                              {x.passed == null || x.passed === false ? (
                                <div className="flex gap-1.5">
                                  {x.passed === false && <StatusChip status="critical">Failed</StatusChip>}
                                  <Button size="sm" variant="success" icon={Check} onClick={() => test.mutate({ id: x.id, passed: true })}>Pass</Button>
                                  {x.passed == null && <Button size="sm" variant="secondary" icon={X} onClick={() => test.mutate({ id: x.id, passed: false })}>Fail</Button>}
                                </div>
                              ) : <StatusChip status="good">Passed</StatusChip>}
                            </div>
                          )
                        })}
                      </div>
                    )}
                    {s.key === 'consent' && <p className="text-[14px] text-text2">Read the consent aloud in the resident's language. Sensors only, no cameras. They can stop at any time.</p>}
                    {s.key === 'contacts' && <p className="text-[14px] text-text2">Add family in the order to call. The care desk is always last.</p>}
                    <div className="mt-4 flex items-center gap-3">
                      {done ? <span className="text-[12.5px] text-text3">{s.done_by} · {fmtDateTime(s.done_at)}</span> : !isNow ? <span className="text-[12.5px] text-text3">After step {d.current + 1}</span> : (
                        <>
                          <Button size="sm" icon={Check} disabled={blocked} loading={step.isPending && step.variables === s.key} onClick={() => step.mutate(s.key)}>Mark done</Button>
                          {blocked && <span className="text-[12.5px] text-text3">Every sensor must pass first</span>}
                        </>
                      )}
                    </div>
                  </Panel>
                )
              })}
            </div>
          </>
        )
      }}</Async>
    </div>
  )
}
