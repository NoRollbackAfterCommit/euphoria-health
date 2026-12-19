import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, Bug, Eye, Save, Send, SlidersHorizontal, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { Async, Button, Card, Input, PageTitle, Panel, SampleDataChip, StatusChip, Toggle } from '../../../components/ui'
import { useResetOn } from '../../../lib/hooks'
import { api, post, put } from '../../../lib/api'
import { fmtDate } from '../../../lib/format'

type Settings = {
  version: number; status: string; approved_by: string | null; pending: { version_no: number } | null
  limits: { key: string; label: string; value: string | number; unit: string | null }[]
  organisms: { id: string; name: string; gram: string | null; is_watchlisted: boolean }[]
  definitions: { id: string; key: string; version_no: number; state: string; title: string; body: string; signed_off_by: string | null; signed_off_at: string | null }[]
}

export function Thresholds() {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['infection', 'settings'], queryFn: () => api<Settings>('/infection/settings') })
  const [edits, setEdits] = useState<Record<string, string>>({})
  useResetOn([q.data?.version], () => setEdits({}))
  const save = useMutation({ mutationFn: () => put('/infection/settings/limits', { limits: edits }), onSuccess: () => { setEdits({}); qc.invalidateQueries({ queryKey: ['infection', 'settings'] }) } })
  const watch = useMutation({ mutationFn: (b: { organism_id: string; watch: boolean }) => post('/infection/settings/watchlist', b), onSuccess: () => qc.invalidateQueries({ queryKey: ['infection', 'settings'] }) })
  const signoff = useMutation({ mutationFn: () => post('/infection/settings/send-for-signoff'), onSuccess: () => qc.invalidateQueries({ queryKey: ['infection', 'settings'] }) })
  const dirty = Object.keys(edits).length > 0
  return (
    <Async q={q}>{(d) => (
      <div className="space-y-5">
        <PageTitle title="Thresholds and definitions" subtitle={`Limits version ${d.version} · approved by ${d.approved_by ?? '—'}`}
          actions={<><SampleDataChip />{d.status === 'in_review' ? <StatusChip status="watch">With the committee chair</StatusChip> : <Button variant="secondary" icon={Send} loading={signoff.isPending} onClick={() => signoff.mutate()}>Send for sign-off</Button>}</>} />
        <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
          <Panel title="Limits" icon={SlidersHorizontal} color="infection" action={d.pending && <StatusChip status="watch">Draft v{d.pending.version_no} waiting</StatusChip>}>
            <div className="grid gap-3 sm:grid-cols-2">
              {d.limits.map((l) => (
                <div key={l.key} className="rounded-2xl border border-line bg-gradient-to-br from-white to-infection-100/40 p-3.5">
                  <div className="text-[13px] font-semibold text-text2">{l.label}</div>
                  <div className="mt-2 flex items-center gap-2"><Input className="w-28 font-heading text-[18px]" value={edits[l.key] ?? l.value} onChange={(e) => setEdits({ ...edits, [l.key]: e.target.value })} /><span className="text-[13px] text-text3">{l.unit}</span></div>
                </div>
              ))}
            </div>
            <p className="mt-3 text-[12.5px] text-text3">All limits are placeholders until the committee sets them.</p>
            {dirty && <div className="mt-3 flex gap-2"><Button variant="secondary" icon={Undo2} onClick={() => setEdits({})}>Discard changes</Button><Button icon={Save} loading={save.isPending} onClick={() => save.mutate()}>Save as draft</Button></div>}
          </Panel>
          <Panel title="Organisms to watch" icon={Eye} color="infection" bodyClass="space-y-2">
            {d.organisms.map((o) => (
              <div key={o.id} className="flex items-center gap-3 rounded-xl border border-line px-3 py-2.5">
                <span className="inline-flex size-8 items-center justify-center rounded-lg" style={{ background: o.is_watchlisted ? '#FFE6EA' : '#F3F5FA', color: o.is_watchlisted ? '#F43F5E' : '#5B6585' }}><Bug className="size-4" /></span>
                <div className="flex-1"><div className="font-semibold italic">{o.name}</div><div className="text-[12px] text-text3">Gram {o.gram}</div></div>
                <Toggle checked={o.is_watchlisted} onChange={(v) => watch.mutate({ organism_id: o.id, watch: v })} label={o.is_watchlisted ? 'Watched' : 'Not watched'} />
              </div>
            ))}
          </Panel>
        </div>
        <Panel title="Definitions" icon={BookOpen} color="infection">
          <div className="grid gap-3 md:grid-cols-3">
            {d.definitions.map((x) => (
              <Card key={x.id} className="p-4">
                <div className="flex items-center gap-2"><span className="rounded-lg bg-infection-100 px-2 py-0.5 font-heading text-[13px] uppercase text-infection-700">{x.key}</span><span className="text-[12.5px] text-text3">v{x.version_no}</span>
                  <span className="ml-auto">{x.state === 'in_use' ? <StatusChip status="good">In use</StatusChip> : <StatusChip status="watch">Draft</StatusChip>}</span></div>
                <div className="mt-2 font-semibold">{x.title}</div>
                <p className="mt-1 text-[13px] text-text2">{x.body}</p>
                <div className="mt-2 text-[12.5px] text-text3">{x.signed_off_by ? `Signed off by ${x.signed_off_by}, ${fmtDate(x.signed_off_at)}` : 'Waiting for the committee chair'}</div>
              </Card>
            ))}
          </div>
        </Panel>
      </div>
    )}</Async>
  )
}
