import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Download, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { ApprovalBar, Async, Button, Card, Modal, PageTitle, SampleDataChip, Select, StatusChip, Textarea, Toggle } from '../../../components/ui'
import { HeatCell } from '../../../components/charts'
import { api, post } from '../../../lib/api'
import { IfCan, useAuth } from '../../../lib/auth'
import { fmtDateTime } from '../../../lib/format'
import type { Antibiogram as AntibiogramData } from '../types'

export function Antibiogram() {
  const { me } = useAuth()
  const qc = useQueryClient()
  const [ward, setWard] = useState('')
  const [sample, setSample] = useState('')
  const [first, setFirst] = useState(true)
  const [back, setBack] = useState(false)
  const [reason, setReason] = useState('')
  const qs = new URLSearchParams({ first_isolate: String(first), ...(ward && { ward }), ...(sample && { sample }) }).toString()
  const q = useQuery({ queryKey: ['infection', 'antibiogram', qs], queryFn: () => api<AntibiogramData>(`/infection/antibiogram?${qs}`), placeholderData: (p) => p })
  const decide = useMutation({
    mutationFn: (b: { decision: string; reason?: string }) => post('/infection/antibiogram/decision', b),
    onSuccess: () => { setBack(false); qc.invalidateQueries({ queryKey: ['infection'] }) },
  })
  return (
    <div className="space-y-5">
      <PageTitle title="Antibiogram" subtitle="Percent susceptible, with the number tested" actions={<><SampleDataChip /><Button variant="secondary" icon={Download}>Export table</Button></>} />
      <Async q={q}>{(d) => (
        <>
          <Card className="flex flex-wrap items-center gap-3 p-4">
            <Select className="max-w-[220px]" value={ward} onChange={(e) => setWard(e.target.value)}><option value="">All wards</option>{d.filters.wards.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}</Select>
            <Select className="max-w-[200px]" value={sample} onChange={(e) => setSample(e.target.value)}><option value="">All samples</option>{d.filters.samples.map((s: string) => <option key={s}>{s}</option>)}</Select>
            <StatusChip status="info">{d.period}</StatusChip>
            <Toggle checked={first} onChange={setFirst} label="First isolate per patient" />
            <div className="ml-auto">{d.status === 'waiting' ? <StatusChip status="watch">Waiting for approval</StatusChip> : d.status === 'approved' ? <StatusChip status="good">Approved</StatusChip> : <StatusChip status="critical" icon={Undo2}>Sent back</StatusChip>}</div>
          </Card>
          <Card className="overflow-x-auto p-4">
            <table className="w-full min-w-[900px] table-fixed border-separate border-spacing-1 text-[13px]">
              <thead>
                <tr>
                  <th className="w-56 text-left align-bottom text-text3 font-semibold">Organism</th>
                  {d.antibiotics.map((a) => <th key={a.id} className="align-bottom"><div className="text-[12px] font-semibold leading-4" title={`${a.name} · ${a.drug_class}`}>{a.code}</div><div className="text-[11px] font-normal text-text3 truncate">{a.name}</div></th>)}
                </tr>
              </thead>
              <tbody>
                {d.organisms.map((o) => (
                  <tr key={o.id}>
                    <td className="pr-2"><div className="font-semibold italic">{o.name}</div><div className="text-[12px] text-text3">{o.isolates} isolates · Gram {o.gram}{o.is_watchlisted ? ' · Watch' : ''}</div></td>
                    {o.cells.map((c) => (
                      <td key={c.antibiotic_id} title={c.state === 'not_tested' ? 'Not tested' : c.state === 'too_few' ? `Too few to judge (${c.n})` : `${c.pct}% susceptible of ${c.n}`}>
                        {c.state === 'not_tested' ? <HeatCell value={null} />
                          : c.state === 'too_few' ? <span className="inline-flex h-9 w-full flex-col items-center justify-center rounded-lg border-2 border-dashed border-strong-line text-[11px] leading-3 text-text3">Too few<span>n={c.n}</span></span>
                          : <div className="relative"><HeatCell value={c.pct} /><span className="absolute bottom-0.5 right-1 text-[9.5px] font-medium text-text3">{c.n}</span></div>}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-3 flex flex-wrap gap-4 text-[12.5px] text-text2">
              {[['#D1FADF', '80% or more'], ['#ECFDF3', '60–79%'], ['#FEF0C7', '40–59%'], ['#FEE4E2', 'Under 40%']].map(([c, l]) => <span key={l} className="inline-flex items-center gap-1.5"><span className="size-3 rounded border border-black/10" style={{ background: c }} />{l}</span>)}
              <span className="inline-flex items-center gap-1.5"><span className="size-3 rounded border-2 border-dashed border-strong-line" />Too few to judge (under {d.min_tested})</span>
              <span className="inline-flex items-center gap-1.5"><span className="size-3 rounded bg-mist" />Not tested</span>
            </div>
          </Card>
          {d.status === 'approved' && d.approval ? (
            <ApprovalBar who="" role="" primary="" onPrimary={() => {}} done={{ by: d.approval.by, at: fmtDateTime(d.approval.decided_at) }} />
          ) : (
            <IfCan module="infection" waitingFor="the microbiologist">
              <ApprovalBar who={me?.full_name ?? ''} role="Microbiologist" primary="Approve antibiogram" primaryIcon={CheckCircle2} loading={decide.isPending}
                onPrimary={() => decide.mutate({ decision: 'approved' })} onSendBack={() => setBack(true)} />
            </IfCan>
          )}
          <Modal open={back} onClose={() => setBack(false)} title="Send back"
            footer={<><Button variant="secondary" onClick={() => setBack(false)}>Cancel</Button><Button disabled={!reason} onClick={() => decide.mutate({ decision: 'sent_back', reason })}>Send back</Button></>}>
            <Textarea placeholder="What needs checking?" value={reason} onChange={(e) => setReason(e.target.value)} />
          </Modal>
        </>
      )}</Async>
    </div>
  )
}
