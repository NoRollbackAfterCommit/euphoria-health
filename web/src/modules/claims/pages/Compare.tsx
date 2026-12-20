import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, ArrowLeft, ArrowRight, CheckCircle2, Clock, Send, Users } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Async, BackLink, Button, Card, DocumentPreview, Select, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { ago } from '../../../lib/format'
import { Flash, type Header } from '../lib'

type Side = { document_id: string; label: string; page_no: number; pages: number; value: string; raw: string; agrees_with: number; check_this: boolean; added_at: string; line: number | null; source: string }
type Cmp = { finding: { id: string; title: string; detail: string; field: string; status: string; kind: string }; claim: Header; sides: Side[]; others: Side[]
  choices: { value: string; raw: string; fix: string }[]; position: number; total: number; prev_id: string | null; next_id: string | null }

const SIDE_COLOR = ['#3A7CC0', '#D92D20']

export function Compare() {
  const { fid = '' } = useParams()
  const nav = useNavigate()
  const qc = useQueryClient()
  const [choice, setChoice] = useState<string | null>(null)
  const [to, setTo] = useState('Billing')
  const [msg, setMsg] = useState<string | null>(null)
  const q = useQuery({ queryKey: ['claims', 'compare', fid], queryFn: () => api<Cmp>(`/claims/findings/${fid}/compare`) })
  const decide = useMutation({
    mutationFn: (later: boolean) => post<{ sent_to?: string }>(`/claims/findings/${fid}/decide`, later ? { later: true } : { value: choice, send_to: to }),
    onSuccess: (r, later) => { qc.invalidateQueries({ queryKey: ['claims'] }); setMsg(later ? 'Left for later' : `Correction sent to ${r.sent_to}`)
      const n = q.data?.next_id; if (n) setTimeout(() => { setMsg(null); setChoice(null); nav(`/claims/findings/${n}/compare`) }, 1200) },
  })

  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => {
        const all = [...d.sides, ...d.others]
        return (
          <>
            <BackLink to={`/claims/${d.claim.id}/check`} label="readiness check" />
            <div className="flex flex-wrap items-center gap-3">
              <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-subtle text-text2"><AlertTriangle className="size-6" /></span>
              <div className="flex-1"><h1 className="text-[21px] leading-7">{d.finding.title}</h1>
                <div className="text-[13.5px] text-text2">{d.claim.patient.name} · {d.claim.package.name}</div></div>
              <div className="flex items-center gap-2">
                <Button size="sm" variant="secondary" icon={ArrowLeft} disabled={!d.prev_id} onClick={() => d.prev_id && nav(`/claims/findings/${d.prev_id}/compare`)}>Prev</Button>
                <span className="rounded-md bg-mist px-2 py-1 text-[13px] font-semibold">{d.position} of {d.total}</span>
                <Button size="sm" variant="secondary" disabled={!d.next_id} onClick={() => d.next_id && nav(`/claims/findings/${d.next_id}/compare`)}>Next <ArrowRight className="size-4" /></Button>
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              {d.sides.map((s, i) => (
                <Card key={s.document_id} className="overflow-hidden">
                  <div className="flex items-center gap-2 border-b border-line px-4 py-3" style={{ boxShadow: `inset 0 2px 0 ${SIDE_COLOR[i]}` }}>
                    <span className="inline-flex size-6 items-center justify-center rounded-full border border-line bg-subtle text-[12px] font-semibold" style={{ color: SIDE_COLOR[i] }}>{String.fromCharCode(65 + i)}</span>
                    <span className="flex-1 font-semibold">{s.label}</span><span className="text-[12.5px] text-text3">p. {s.page_no} of {s.pages}</span>
                  </div>
                  <div className="p-4">
                    <div className="mb-3 flex items-end gap-3">
                      <div><div className="text-[12px] capitalize text-text3">{d.finding.field}</div><div className="text-[24px] font-semibold leading-8 tabular-nums" style={{ color: SIDE_COLOR[i] }}>{s.value}</div></div>
                      <div className="ml-auto text-right">
                        {s.check_this ? <span className="inline-flex items-center gap-1 rounded-md bg-[#FEF6E7] px-2 py-1 text-[12px] font-semibold text-[#93520C]"><AlertTriangle className="size-3.5" />Check this one</span>
                          : <span className="inline-flex items-center gap-1 rounded-md bg-good-bg px-2 py-1 text-[12px] font-semibold text-[#067647]"><Users className="size-3.5" />{s.agrees_with} others agree</span>}
                        <div className="mt-1 text-[12px] text-text3">Added {ago(s.added_at)}</div>
                      </div>
                    </div>
                    <DocumentPreview title={s.source} lines={14} highlight={s.line ?? undefined} color={SIDE_COLOR[i]} />
                  </div>
                </Card>
              ))}
            </div>

            <Card className="p-5">
              <div className="mb-3 text-[15px] font-semibold">Every document that shows the {d.finding.field}</div>
              <div className="flex flex-wrap gap-2">
                {all.map((s) => {
                  const ci = d.choices.findIndex((c) => c.raw === s.raw)
                  const col = ci === 0 ? '#3A7CC0' : ci === 1 ? '#D92D20' : '#64748B'
                  return (
                    <div key={s.document_id} className="flex items-center gap-2 rounded-lg border px-3 py-2" style={{ borderColor: `${col}55`, background: `${col}0D` }}>
                      <span className="size-2.5 rounded-full" style={{ background: col }} /><span className="text-[13px] text-text2">{s.label}</span><b className="text-[13.5px]">{s.value}</b>
                    </div>
                  )
                })}
              </div>
            </Card>

            <Card className="p-5">
              <div className="mb-3 text-[15px] font-semibold">Which is right?</div>
              <div className="grid gap-3 md:grid-cols-2">
                {d.choices.map((c, i) => {
                  const n = all.filter((s) => s.raw === c.raw).length
                  const on = choice === c.value
                  return (
                    <button key={c.raw} onClick={() => { setChoice(c.value); const f = c.fix.toLowerCase(); setTo(f.includes('insurance desk') ? 'Insurance desk' : f.includes('doctor') ? 'Treating doctor' : 'Billing') }}
                      className={clsx('flex items-center gap-3 rounded-lg border-2 p-4 text-left transition', on ? 'bg-white ' : 'border-line hover:bg-mist')}
                      style={on ? { borderColor: SIDE_COLOR[i] } : undefined}>
                      <span className={clsx('inline-flex size-7 shrink-0 items-center justify-center rounded-full border-2')} style={{ borderColor: SIDE_COLOR[i], background: on ? SIDE_COLOR[i] : 'white' }}>
                        {on && <CheckCircle2 className="size-5 text-white" />}</span>
                      <div className="flex-1"><div className="text-[19px] font-semibold leading-7" style={{ color: SIDE_COLOR[i] }}>{c.value}</div><div className="text-[12.5px] text-text2">{c.fix}</div></div>
                      <span className="rounded-md bg-mist px-2 py-1 text-[12px] font-semibold">{n} doc{n === 1 ? '' : 's'}</span>
                    </button>
                  )
                })}
              </div>
              <div className="mt-4 flex flex-wrap items-center gap-3">
                <span className="text-[13.5px] text-text2">Send the correction to</span>
                <div className="w-[180px]"><Select value={to} onChange={(e) => setTo(e.target.value)}>{['Billing', 'Treating doctor', 'Insurance desk'].map((x) => <option key={x}>{x}</option>)}</Select></div>
                <div className="ml-auto flex gap-2">
                  <Button variant="secondary" icon={Clock} onClick={() => decide.mutate(true)}>Decide later</Button>
                  <Button icon={Send} disabled={!choice} loading={decide.isPending} onClick={() => decide.mutate(false)}>Send correction</Button>
                </div>
              </div>
              {msg && <div className="mt-3"><Flash msg={msg} /></div>}
            </Card>
            <div className="text-center"><Link className="text-[13px] font-semibold text-cobalt-text hover:underline" to={`/claims/${d.claim.id}/check`}>Back to the fix list</Link></div>
          </>
        )
      }}</Async>
    </div>
  )
}
