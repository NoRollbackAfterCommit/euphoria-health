import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, CheckCheck, GitCompareArrows, ReceiptIndianRupee, RefreshCw, RotateCcw, Send, ShieldCheck, ThumbsUp } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Async, BackLink, Button, Card, ProgressRing, SourceChip, clsx } from '../../../components/ui'
import { api, patch, post } from '../../../lib/api'
import { fmtDateTime } from '../../../lib/format'
import { ClaimHeader, Flash, KIND, READY, WhoChip, type Header, DocModal } from '../lib'

type Finding = { id: string; n: number; kind: string; severity: 'blocker' | 'fix'; title: string; detail: string | null; how_to_fix: string | null; who: string
  status: 'open' | 'fixed' | 'accepted'; sources: { label: string; document_id: string | null }[]; claim_document_id: string | null }
type Check_ = Header & { check: { id: string; verdict: string; verdict_word: string; at: string; rule_version: number; documents: number; pages: number } | null
  findings: Finding[]; fixed: number; total: number }

export function CheckResult() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const [flash, setFlash] = useState<string | null>(null)
  const [doc, setDoc] = useState<string | null>(null)
  const q = useQuery({ queryKey: ['claims', 'check', id], queryFn: () => api<Check_>(`/claims/${id}/check`) })
  const say = (m: string) => { setFlash(m); qc.invalidateQueries({ queryKey: ['claims'] }); setTimeout(() => setFlash(null), 3500) }
  const rerun = useMutation({ mutationFn: () => post(`/claims/${id}/check`), onSuccess: () => say('Checked again') })
  const status = useMutation({ mutationFn: (v: { f: Finding; s: string }) => patch(`/claims/findings/${v.f.id}`, { status: v.s }),
    onSuccess: (_, v) => say(v.s === 'open' ? 'Opened again' : v.s === 'fixed' ? 'Marked fixed' : 'Accepted as it is') })
  const ask = useMutation({ mutationFn: (f: Finding) => post(`/claims/${id}/documents/${f.claim_document_id}/request`, {}), onSuccess: () => say('Ward nurse asked') })

  return (
    <div className="space-y-5">
      <BackLink to={`/claims/${id}`} label="claim file" />
      <Async q={q}>{(c) => {
        const R = READY[c.readiness]
        const open = c.findings.filter((f) => f.status === 'open')
        const kinds = Object.entries(c.findings.reduce<Record<string, number>>((a, f) => (f.status === 'open' && (a[f.kind] = (a[f.kind] ?? 0) + 1), a), {}))
        return (
          <>
            <ClaimHeader h={c} />
            <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
              <Card className="relative overflow-hidden p-5 text-center lg:sticky lg:top-4 lg:self-start">
                <div className="absolute inset-x-0 top-0 h-0.5" style={{ background: R.color }} />
                <div className="mx-auto w-fit"><ProgressRing value={c.fixed} max={Math.max(c.total, 1)} size={150} stroke={13} color={R.color}
                  label={<div><div className="text-[24px] font-semibold leading-8 tabular-nums">{c.fixed}/{c.total}</div><div className="text-[12px] text-text2">fixed</div></div>} /></div>
                <div className="mt-3 inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-[15px] font-semibold" style={{ background: `${R.color}1F`, color: R.color }}>
                  <R.icon className="size-5" />{c.check?.verdict_word ?? R.label}</div>
                {c.check && <div className="mt-3 grid grid-cols-3 gap-2 text-[12px]">
                  <Mini v={c.check.documents} l="documents" /><Mini v={c.check.pages} l="pages" /><Mini v={`v${c.check.rule_version}`} l="rules" /></div>}
                <div className="mt-3 text-[12px] text-text3">Checked {fmtDateTime(c.check?.at)}</div>
                <Button variant="secondary" className="mt-3 w-full" icon={RefreshCw} loading={rerun.isPending} onClick={() => rerun.mutate()}>Check again</Button>
              </Card>
              <div className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  {Object.entries(KIND).filter(([k]) => k !== 'other').map(([k, K]) => {
                    const n = kinds.find(([x]) => x === k)?.[1] ?? 0
                    return (
                      <div key={k} className={clsx('flex items-center gap-3 rounded-lg border p-3.5', n ? 'border-transparent' : 'border-line bg-white opacity-60')}
                        style={n ? { background: `${K.color}14` } : undefined}>
                        <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: K.color }}><K.icon className="size-[18px]" /></span>
                        <div><div className="text-[19px] font-semibold leading-7">{n}</div><div className="text-[12.5px] text-text2">{K.label.toLowerCase()}</div></div>
                      </div>
                    )
                  })}
                </div>
                <Flash msg={flash} />
                {!open.length && (
                  <Card className="flex items-center gap-4 bg-good-bg p-5">
                    <ShieldCheck className="size-10 text-good" />
                    <div className="flex-1"><div className="text-[19px] font-semibold leading-7">Nothing left to fix</div><div className="text-[13px] text-text2">The billing manager can approve the file.</div></div>
                    <Link to={`/claims/approve/${id}`}><Button icon={CheckCheck}>Go to approval</Button></Link>
                  </Card>
                )}
                {c.findings.map((f) => <FindingCard key={f.id} f={f} claimId={id} onStatus={(s) => status.mutate({ f, s })} onAsk={() => ask.mutate(f)} onDoc={setDoc} />)}
              </div>
            </div>
          </>
        )
      }}</Async>
      <DocModal id={doc} onClose={() => setDoc(null)} />
    </div>
  )
}

function FindingCard({ f, claimId, onStatus, onAsk, onDoc }: { f: Finding; claimId: string; onStatus: (s: string) => void; onAsk: () => void; onDoc: (id: string) => void }) {
  const K = KIND[f.kind] ?? KIND.other
  const closed = f.status !== 'open'
  return (
    <Card className={clsx('flex gap-4 p-4 transition', closed && 'opacity-60')}>
      <div className="flex flex-col items-center gap-2">
        <span className="inline-flex size-11 items-center justify-center rounded-lg text-white" style={{ background: closed ? '#17A05D' : K.color }}>
          {closed ? <Check className="size-5.5" /> : <K.icon className="size-5.5" />}</span>
        <span className="text-[12px] font-semibold text-text3">#{f.n}</span>
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className={clsx('text-[15px] font-semibold', closed && 'line-through')}>{f.title}</span>
          {f.severity === 'blocker' && !closed && <span className="rounded-md bg-critical-bg px-2 py-0.5 text-[11px] font-semibold uppercase text-critical">Blocks</span>}
          {closed && <span className="rounded-md bg-good-bg px-2 py-0.5 text-[11px] font-semibold uppercase text-[#067647]">{f.status}</span>}
        </div>
        {f.detail && <div className="mt-0.5 text-[13.5px] text-text2">{f.detail}</div>}
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <WhoChip who={f.who} />
          {f.sources.map((s) => <SourceChip key={s.label} onClick={s.document_id ? () => onDoc(s.document_id!) : undefined}>{s.label}</SourceChip>)}
        </div>
        {f.how_to_fix && !closed && <div className="mt-2 rounded-lg bg-[#FFFAEB] px-3 py-2 text-[13px] text-[#92400e]">→ {f.how_to_fix}</div>}
      </div>
      <div className="flex w-[170px] shrink-0 flex-col items-stretch gap-2">
        {closed ? <Button size="sm" variant="ghost" icon={RotateCcw} onClick={() => onStatus('open')}>Open again</Button> : <>
          {f.kind === 'mismatch' && <Link to={`/claims/findings/${f.id}/compare`}><Button size="sm" className="w-full" icon={GitCompareArrows}>Compare</Button></Link>}
          {f.kind === 'bill_outside_package' && <Link to={`/claims/${claimId}/bill`}><Button size="sm" className="w-full" icon={ReceiptIndianRupee}>Bill check</Button></Link>}
          {(f.kind === 'missing_document' || f.kind === 'unreadable') && f.claim_document_id && <Button size="sm" icon={Send} onClick={onAsk}>Ask ward</Button>}
          <Button size="sm" variant="success" icon={Check} onClick={() => onStatus('fixed')}>Fixed</Button>
          {f.severity !== 'blocker' && <Button size="sm" variant="secondary" icon={ThumbsUp} onClick={() => onStatus('accepted')}>Accept as is</Button>}
        </>}
      </div>
    </Card>
  )
}

function Mini({ v, l }: { v: React.ReactNode; l: string }) {
  return <div className="rounded-lg bg-mist py-2"><div className="text-[15px] font-semibold">{v}</div><div className="text-text3">{l}</div></div>
}
