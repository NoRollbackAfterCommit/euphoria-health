import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ChevronRight, ClipboardCheck, FileText, Globe, History, ShieldCheck, Sparkles, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApprovalBar, Async, Avatar, BackLink, Button, Card, EmptyState, Input, Modal, ModuleHero, Textarea, clsx } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { fmtDateTime } from '../../../lib/format'
import { ClaimHeader, Flash, KIND, ReadyChip, SchemeChip, dischargeLabel, type Header } from '../lib'

type Pack = Header & { documents: { n: number; doc_type: string; label: string; state: string; pages: number; changed: boolean }[]; pages: number; changed: number
  check: { verdict: string; at: string } | null; fixed: { title: string; kind: string; resolved_at: string; by: string | null }[]; found: number
  last_decision: { decision: string; by: string; at: string; reason: string | null } | null; can_approve: boolean }

const DOC_COLORS = ['#F59E0B', '#F97316', '#EC4899', '#8B5CF6', '#0EA5E9', '#14B8A6', '#22C55E', '#2545F5']

export function ApproveList() {
  const nav = useNavigate()
  const q = useQuery({ queryKey: ['claims', 'approvals'], queryFn: () => api<Header[]>('/claims/approvals/list') })
  return (
    <div className="space-y-5">
      <ModuleHero module="claims" icon={ClipboardCheck} title="Approve the file" subtitle="Ready files wait for the billing manager"
        stats={q.data && [{ label: 'waiting', value: q.data.filter((x) => x.status === 'ready').length, icon: ShieldCheck },
          { label: 'approved, no portal ref', value: q.data.filter((x) => x.status === 'approved').length, icon: Globe }]} />
      <Async q={q}>{(rows) => rows.length === 0 ? <Card><EmptyState icon={ShieldCheck} color="claims" title="Nothing waiting" /></Card> : (
        <div className="grid gap-3 md:grid-cols-2">
          {rows.map((c) => (
            <button key={c.id} onClick={() => nav(`/claims/approve/${c.id}`)} className="group flex items-center gap-4 rounded-2xl border border-line bg-white p-4 text-left hover:shadow-md">
              <Avatar name={c.patient.name} size={44} />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2"><b className="truncate">{c.patient.name}, {c.patient.age}</b>{c.status === 'approved' ? <span className="rounded-full bg-[#E0F2FE] px-2 py-0.5 text-[11.5px] font-bold text-[#0369a1]">Approved · add portal ref</span> : <ReadyChip r={c.readiness} />}</div>
                <div className="truncate text-[13px] text-text2">{c.package.name}</div>
                <div className="mt-1.5 flex items-center gap-2"><SchemeChip s={c.scheme} /><span className="text-[12.5px] text-text3">Discharge {dischargeLabel(c)}</span></div>
              </div>
              <ChevronRight className="size-5 text-text3 group-hover:translate-x-0.5" />
            </button>
          ))}
        </div>)}
      </Async>
    </div>
  )
}

export function ApproveFile() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const { me, hasRole } = useAuth()
  const [back, setBack] = useState(false)
  const [reason, setReason] = useState('')
  const [ref, setRef] = useState('')
  const [msg, setMsg] = useState<{ m: string; bad?: boolean } | null>(null)
  const q = useQuery({ queryKey: ['claims', 'pack', id], queryFn: () => api<Pack>(`/claims/${id}/pack`) })
  const refresh = (m: string) => { setMsg({ m }); qc.invalidateQueries({ queryKey: ['claims'] }) }
  const fail = (e: Error) => setMsg({ m: e.message, bad: true })
  const approve = useMutation({ mutationFn: () => post(`/claims/${id}/approve`), onSuccess: () => refresh('File approved. Upload it on the payer portal.'), onError: fail })
  const sendBack = useMutation({ mutationFn: () => post(`/claims/${id}/send-back`, { reason }), onSuccess: () => { setBack(false); refresh('Sent back to the insurance desk') }, onError: fail })
  const reference = useMutation({ mutationFn: () => post(`/claims/${id}/reference`, { reference: ref }), onSuccess: () => refresh('Portal reference saved'), onError: fail })

  return (
    <div className="space-y-5">
      <BackLink to="/claims/approve" label="approvals" />
      <Async q={q}>{(p) => (
        <>
          <ClaimHeader h={p} />
          <div className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
            <Card className="p-5">
              <div className="mb-4 flex items-center gap-3">
                <FileText className="size-5 text-[#F59E0B]" /><span className="font-heading text-[18px]">Claim pack</span>
                <span className="rounded-full bg-[#FEF3C7] px-2.5 py-0.5 text-[12.5px] font-bold text-[#b45309]">{p.documents.length} documents · {p.pages} pages</span>
                {p.changed > 0 && <span className="rounded-full bg-[#EDE9FE] px-2.5 py-0.5 text-[12.5px] font-bold text-[#6d28d9]">{p.changed} changed since first check</span>}
              </div>
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 xl:grid-cols-4">
                {p.documents.map((d, i) => {
                  const col = DOC_COLORS[i % DOC_COLORS.length]
                  return (
                    <div key={d.n} className={clsx('relative overflow-hidden rounded-xl border bg-white p-3', d.changed ? 'border-[#8B5CF6] ring-2 ring-[#8B5CF6]/20' : 'border-line')}>
                      <div className="absolute inset-y-0 left-0 w-1" style={{ background: col }} />
                      <div className="flex items-center gap-2"><span className="inline-flex size-6 items-center justify-center rounded-md text-[11px] font-bold text-white" style={{ background: col }}>{d.n}</span>
                        {d.state === 'present' ? <CheckCircle2 className="ml-auto size-4 text-good" /> : <span className="ml-auto text-[11px] font-bold text-critical">{d.state}</span>}</div>
                      <div className="mt-2 line-clamp-2 text-[12.5px] font-semibold leading-4">{d.label}</div>
                      <div className="mt-1 text-[11.5px] text-text3">{d.pages} p.{d.changed && <span className="ml-1 font-bold text-[#6d28d9]">· new</span>}</div>
                    </div>
                  )
                })}
              </div>
            </Card>
            <div className="space-y-4">
              <Card className="p-5">
                <div className="mb-3 flex items-center gap-2"><History className="size-5 text-[#22C55E]" /><span className="font-heading text-[18px]">What was fixed</span>
                  <span className="ml-auto font-heading text-[22px] text-good">{p.fixed.length}/{p.found}</span></div>
                <ol className="relative space-y-3 border-l-2 border-good/30 pl-5">
                  {p.fixed.map((f) => {
                    const K = KIND[f.kind] ?? KIND.other
                    return (
                      <li key={f.title} className="relative">
                        <span className="absolute -left-[29px] top-0.5 inline-flex size-4 items-center justify-center rounded-full bg-good ring-4 ring-white" />
                        <div className="flex items-center gap-2 text-[13.5px] font-semibold"><K.icon className="size-4" style={{ color: K.color }} />{f.title}</div>
                        <div className="text-[12px] text-text3">{f.by ?? '—'} · {fmtDateTime(f.resolved_at)}</div>
                      </li>
                    )
                  })}
                  {!p.fixed.length && <li className="text-[13px] text-text3">No fixes were needed.</li>}
                </ol>
              </Card>
              <Card className="p-5">
                <div className="flex items-center gap-3">
                  <Sparkles className="size-5 text-[#F59E0B]" />
                  <div className="flex-1"><div className="font-semibold">Last readiness check</div><div className="text-[12.5px] text-text3">{fmtDateTime(p.check?.at)}</div></div>
                  <ReadyChip r={p.readiness} />
                </div>
                {p.last_decision && <div className="mt-3 rounded-xl bg-mist px-3 py-2 text-[13px]"><b className="capitalize">{p.last_decision.decision.replace('_', ' ')}</b> by {p.last_decision.by} · {fmtDateTime(p.last_decision.at)}{p.last_decision.reason && <> — “{p.last_decision.reason}”</>}</div>}
              </Card>
            </div>
          </div>
          {msg && <Flash msg={msg.m} tone={msg.bad ? 'bad' : 'good'} />}

          {p.status === 'approved' || p.status === 'submitted' ? (
            <>
              <ApprovalBar who={p.approved_by ?? ''} role="Billing manager" primary="" onPrimary={() => {}} done={{ by: p.approved_by ?? '—', at: fmtDateTime(p.approved_at) }} />
              <Card className="flex flex-wrap items-center gap-3 p-5">
                <span className="inline-flex size-11 items-center justify-center rounded-2xl bg-gradient-to-br from-[#0ea5e9] to-[#2545F5] text-white"><Globe className="size-5" /></span>
                <div className="flex-1"><div className="font-heading text-[17px]">Payer portal reference</div><div className="text-[12.5px] text-text2">Upload the pack on the portal, then record its reference here</div></div>
                {p.payer_reference ? <span className="rounded-xl bg-good-bg px-4 py-2 font-heading text-[18px] text-[#0c7a4d]">{p.payer_reference}</span> : <>
                  <div className="w-[220px]"><Input placeholder="[PORTAL REF]" value={ref} onChange={(e) => setRef(e.target.value)} /></div>
                  <Button icon={CheckCircle2} disabled={!ref.trim()} loading={reference.isPending} onClick={() => reference.mutate()}>Save</Button></>}
              </Card>
            </>
          ) : hasRole('billing_manager') ? (
            p.can_approve ? <ApprovalBar who={me?.full_name ?? ''} role="Billing manager" primary="Approve the claim file" onPrimary={() => approve.mutate()} loading={approve.isPending} onSendBack={() => setBack(true)} />
              : <Card className="p-4 text-[14px] text-text2">The file is not Ready yet. Fix the open items first.</Card>
          ) : (
            <Card className="flex items-center gap-3 p-4"><ShieldCheck className="size-5 text-[#F59E0B]" /><span className="text-[14px]">Waiting for the <b>billing manager</b> to approve.</span></Card>
          )}
        </>
      )}</Async>
      <Modal open={back} onClose={() => setBack(false)} title="Send back to the insurance desk"
        footer={<><Button variant="secondary" onClick={() => setBack(false)}>Cancel</Button><Button variant="danger" icon={Undo2} loading={sendBack.isPending} onClick={() => sendBack.mutate()}>Send back</Button></>}>
        <Textarea placeholder="What needs to change?" value={reason} onChange={(e) => setReason(e.target.value)} />
      </Modal>
    </div>
  )
}
