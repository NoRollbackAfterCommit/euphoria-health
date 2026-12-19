import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BadgeCheck, CheckCircle2, CircleHelp, Eraser, FileWarning, ReceiptIndianRupee, XCircle } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Async, BackLink, Button, Card, Input, Modal, SourceChip, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { ClaimHeader, Flash, type Header } from '../lib'
import { DocModal } from './ClaimFile'

type Line = { id: string; line_no: number; description: string; amount: string; covered: 'in_package' | 'outside_package' | 'unclear'; covered_word: string; note: string | null; source: string; document_id: string | null }
type Bill_ = Header & { lines: Line[]; counts: Record<string, number>; totals: { bill: string; bill_lines: number; outside: string; outside_lines: number; package_rate: string; rule_version: number | null } }

const COV = {
  outside_package: { icon: XCircle, color: '#F43F5E', bg: '#FFF1F3' },
  unclear: { icon: CircleHelp, color: '#F59E0B', bg: '#FFFBEB' },
  in_package: { icon: CheckCircle2, color: '#22C55E', bg: '#FFFFFF' },
}

export function Bill() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const [sel, setSel] = useState<string[]>([])
  const [appr, setAppr] = useState<Line | null>(null)
  const [note, setNote] = useState('')
  const [doc, setDoc] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const q = useQuery({ queryKey: ['claims', 'bill', id], queryFn: () => api<Bill_>(`/claims/${id}/bill`) })
  const say = (m: string) => { setMsg(m); qc.invalidateQueries({ queryKey: ['claims'] }); setTimeout(() => setMsg(null), 3500) }
  const remove = useMutation({ mutationFn: () => post<{ requested: number }>(`/claims/${id}/bill/remove-request`, { line_ids: sel.length ? sel : null }),
    onSuccess: (r) => { setSel([]); say(`Billing asked to take off ${r.requested} line${r.requested === 1 ? '' : 's'}`) } })
  const approve = useMutation({ mutationFn: () => post(`/claims/bill-lines/${appr!.id}/payer-approval`, { note: note || null }),
    onSuccess: () => { setAppr(null); setNote(''); say('Payer approval recorded') } })

  return (
    <div className="space-y-5">
      <BackLink to={`/claims/${id}/check`} label="readiness check" />
      <Async q={q}>{(b) => {
        const n = b.counts
        const seg = [['in_package', n.in_package ?? 0], ['unclear', n.unclear ?? 0], ['outside_package', n.outside_package ?? 0]] as const
        return (
          <>
            <ClaimHeader h={b} />
            <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
              <Card className="p-5">
                <div className="mb-3 flex items-center gap-2"><ReceiptIndianRupee className="size-5 text-[#F97316]" /><span className="font-heading text-[18px]">Final bill against the package</span></div>
                <div className="flex h-9 overflow-hidden rounded-xl">
                  {seg.map(([k, v]) => v > 0 && (
                    <div key={k} className="flex items-center justify-center text-[13px] font-bold text-white" style={{ flex: v, background: COV[k].color }}>{v}</div>
                  ))}
                </div>
                <div className="mt-2 flex flex-wrap gap-4 text-[12.5px]">
                  {seg.map(([k, v]) => <span key={k} className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-full" style={{ background: COV[k].color }} />{v} {k === 'in_package' ? 'covered' : k === 'unclear' ? 'need a document' : 'outside package'}</span>)}
                </div>
              </Card>
              <div className="grid grid-cols-3 gap-3">
                <Money label="Bill total" v={b.totals.bill} sub={`${b.totals.bill_lines} lines`} color="#0EA5E9" />
                <Money label="Package rate" v={b.totals.package_rate} sub={`rules v${b.totals.rule_version ?? '—'}`} color="#8B5CF6" />
                <Money label="Outside" v={b.totals.outside} sub={`${b.totals.outside_lines} lines`} color="#F43F5E" />
              </div>
            </div>
            <Flash msg={msg} />

            <Card className="overflow-hidden">
              <div className="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3">
                <span className="font-heading text-[18px]">Bill lines</span>
                <span className="text-[13px] text-text3">{sel.length ? `${sel.length} selected` : 'Tick the lines to take off'}</span>
                <Button className="ml-auto" variant="danger" icon={Eraser} disabled={!(n.outside_package ?? 0)} loading={remove.isPending} onClick={() => remove.mutate()}>
                  {sel.length ? `Ask Billing to remove ${sel.length}` : 'Ask Billing to remove all outside'}</Button>
              </div>
              <div className="divide-y divide-line">
                {b.lines.map((l) => {
                  const C = COV[l.covered]
                  return (
                    <div key={l.id} className="flex flex-wrap items-center gap-4 px-5 py-3" style={{ background: C.bg }}>
                      <input type="checkbox" className="size-4 accent-[#F43F5E]" disabled={l.covered !== 'outside_package'} checked={sel.includes(l.id)}
                        onChange={(e) => setSel((s) => e.target.checked ? [...s, l.id] : s.filter((x) => x !== l.id))} />
                      <span className="w-8 text-[12px] font-bold text-text3">#{l.line_no}</span>
                      <C.icon className="size-5" style={{ color: C.color }} />
                      <div className="min-w-[200px] flex-1"><div className="font-semibold">{l.description}</div>{l.note && <div className="text-[12.5px] text-text2">{l.note}</div>}</div>
                      <SourceChip onClick={l.document_id ? () => setDoc(l.document_id) : undefined}>{l.source}</SourceChip>
                      <span className="w-[90px] text-right text-[13px] font-semibold text-text2">{l.amount}</span>
                      <span className={clsx('w-[130px] rounded-full px-2.5 py-1 text-center text-[12px] font-bold')} style={{ background: `${C.color}1F`, color: C.color === '#F59E0B' ? '#b45309' : C.color }}>{l.covered_word}</span>
                      <div className="w-[150px] text-right">
                        {l.covered === 'outside_package' && <Button size="sm" variant="secondary" icon={BadgeCheck} onClick={() => setAppr(l)}>Payer approved</Button>}
                      </div>
                    </div>
                  )
                })}
              </div>
            </Card>
          </>
        )
      }}</Async>
      <Modal open={!!appr} onClose={() => setAppr(null)} title="Record a payer approval"
        footer={<><Button variant="secondary" onClick={() => setAppr(null)}>Cancel</Button><Button icon={BadgeCheck} loading={approve.isPending} onClick={() => approve.mutate()}>Record approval</Button></>}>
        <div className="space-y-3">
          <div className="flex items-center gap-3 rounded-xl bg-mist p-3"><FileWarning className="size-5 text-[#F43F5E]" /><b>{appr?.description}</b></div>
          <Input placeholder="Approval reference or note" value={note} onChange={(e) => setNote(e.target.value)} />
          <p className="text-[12.5px] text-text3">The line will count as covered. This is written to the audit log.</p>
        </div>
      </Modal>
      <DocModal id={doc} onClose={() => setDoc(null)} />
    </div>
  )
}

function Money({ label, v, sub, color }: { label: string; v: string; sub: string; color: string }) {
  return (
    <Card className="p-4">
      <div className="mb-2 h-1.5 w-10 rounded-full" style={{ background: color }} />
      <div className="text-[12px] text-text3">{label}</div>
      <div className="font-heading text-[18px]" style={{ color }}>{v}</div>
      <div className="text-[12px] text-text2">{sub}</div>
    </Card>
  )
}
