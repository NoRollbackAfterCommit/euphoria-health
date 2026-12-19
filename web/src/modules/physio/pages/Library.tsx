import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Camera, CheckCircle2, CircleSlash, Plus, Search, Settings2, TriangleAlert, Users } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Button, Card, Chip, EmptyState, Field, Input, Modal, PageTitle, SampleDataChip, StatusChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { ExerciseFigure } from '../lib'

const stateMeta = {
  ready: { label: 'Ready', status: 'good' as const, icon: CheckCircle2 },
  limits_not_set: { label: 'Limits not set', status: 'watch' as const, icon: TriangleAlert },
  not_in_use: { label: 'Not in use', status: 'neutral' as const, icon: CircleSlash },
}

export function Library() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const [joint, setJoint] = useState('')
  const [state, setState] = useState('')
  const [search, setSearch] = useState('')
  const [adding, setAdding] = useState(false)
  const [nw, setNw] = useState({ name: '', name_bn: '', body_region: '' })
  const q = useQuery({ queryKey: ['physio', 'exercises'], queryFn: () => api<any>('/physio/exercises') })
  const add = useMutation({ mutationFn: () => post<any>('/physio/exercises', { ...nw, joints_measured: [] }), onSuccess: (r) => { qc.invalidateQueries({ queryKey: ['physio', 'exercises'] }); nav(`/physio/exercises/${r.id}`) } })
  return (
    <div className="space-y-5">
      <PageTitle title="Exercise library" subtitle="Line drawings, joints measured and camera position" actions={<><SampleDataChip /><Button className="bg-physio-500 hover:bg-physio-700 shadow-none" icon={Plus} onClick={() => setAdding(true)}>Add an exercise</Button></>} />
      <Async q={q}>{(d) => {
        const items = d.items.filter((e: any) => (!joint || e.joints_measured.includes(joint)) && (!state || e.state === state) && (!search || e.name.toLowerCase().includes(search.toLowerCase())))
        return (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <Chip color="physio" active={!joint && !state} onClick={() => { setJoint(''); setState('') }}>All {d.items.length}</Chip>
              {d.joints.map((j: string) => <Chip key={j} color="physio" active={joint === j} onClick={() => setJoint(joint === j ? '' : j)}>{j[0].toUpperCase() + j.slice(1)}</Chip>)}
              <Chip color="claims" icon={TriangleAlert} active={state === 'limits_not_set'} onClick={() => setState(state === 'limits_not_set' ? '' : 'limits_not_set')}>Limits not set</Chip>
              <div className="relative ml-auto w-64"><Search className="absolute left-3 top-3 size-4 text-text3" /><Input className="pl-9" placeholder="Find an exercise" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
            </div>
            {items.length === 0 && <EmptyState icon={Search} color="physio" title="No exercise matches" />}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {items.map((e: any) => {
                const m = stateMeta[e.state as keyof typeof stateMeta]
                return (
                  <Card key={e.id} className="cursor-pointer overflow-hidden transition hover:-translate-y-0.5 hover:shadow-[0_10px_24px_-14px_rgba(14,22,51,.4)]" onClick={() => nav(`/physio/exercises/${e.id}`)}>
                    <div className="flex justify-center bg-gradient-to-br from-physio-100 to-[#ecfccb] py-4"><ExerciseFigure drawing={e.drawing_key} size={120} bg={false} /></div>
                    <div className="p-4">
                      <div className="flex items-start gap-2"><div className="min-w-0 flex-1"><div className="font-heading text-[16px] leading-5">{e.name}</div><div className="text-[13px] text-text3">{e.name_bn}</div></div><StatusChip status={m.status} icon={m.icon}>{m.label}</StatusChip></div>
                      <div className="mt-3 flex flex-wrap gap-1.5">{e.joints_measured.map((j: string) => <span key={j} className="rounded-full bg-physio-100 px-2.5 py-0.5 text-[12px] font-semibold text-physio-700">{j}</span>)}</div>
                      <div className="mt-3 flex items-center gap-3 text-[12.5px] text-text3">
                        <span className="inline-flex items-center gap-1"><Camera className="size-3.5" />{e.camera_position?.split(',')[0] ?? '—'}</span>
                        <span className="ml-auto inline-flex items-center gap-1 font-semibold text-text2"><Users className="size-3.5" />{e.patients}</span>
                      </div>
                      {e.state === 'limits_not_set' && <Button size="sm" variant="secondary" icon={Settings2} className="mt-3 w-full" onClick={(ev) => { ev.stopPropagation(); nav(`/physio/exercises/${e.id}`) }}>Set limits</Button>}
                    </div>
                  </Card>
                )
              })}
            </div>
          </>
        )
      }}</Async>
      <Modal open={adding} onClose={() => setAdding(false)} title="Add an exercise" footer={<><Button variant="secondary" onClick={() => setAdding(false)}>Cancel</Button><Button disabled={!nw.name} loading={add.isPending} onClick={() => add.mutate()}>Add and set up</Button></>}>
        <div className="space-y-3">
          <Field label="Name"><Input value={nw.name} onChange={(e) => setNw({ ...nw, name: e.target.value })} /></Field>
          <Field label="Name in Bengali"><Input value={nw.name_bn} onChange={(e) => setNw({ ...nw, name_bn: e.target.value })} /></Field>
          <Field label="Body region"><Input value={nw.body_region} onChange={(e) => setNw({ ...nw, body_region: e.target.value })} /></Field>
        </div>
      </Modal>
    </div>
  )
}
