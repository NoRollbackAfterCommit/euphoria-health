import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, BookText, CheckCircle2, FilePlus2, GitBranch, Languages, ListChecks, Search, Send, Settings2 } from 'lucide-react'
import { useState } from 'react'
import {
  ApprovalBar, Async, Avatar, Button, Card, EmptyState, Field, Input, Modal, PageTitle, Select, StatusChip, Steps, Tabs, Textarea, clsx,
} from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { IfCan, useAuth } from '../../../lib/auth'
import { fmtDate } from '../../../lib/format'
import { moduleTheme } from '../../theme'
import { ModuleIcon, Segment, asModule, moduleName } from '../lib'

type Item = { kind: 'pack' | 'template'; id: string; module: string; key: string; name: string; status: string; version: number; approver: string | null; languages: string[] | null; updated_at: string }
type Approval = { decision: string; reason: string | null; decided_as_role: string | null; decided_at: string; by: string }
type TemplateD = {
  id: string; name: string; module: string; status: string; versions: { version_no: number; approved_at: string | null; approved_by: string | null; bodies: Record<string, string>; created_at: string }[]
  compare: { before: string | null; before_version: number | null; after: string | null; after_version: number | null; gloss: string | null }
  steps: { key: string; label: string; done: boolean }[]; approvals: Approval[]
}
type PackD = { id: string; name: string; module: string; status: string; versions: { id: string; version_no: number; definition: Record<string, unknown>; change_note: string | null; created_at: string; approved_at: string | null; changed_by: string | null; approved_by: string | null }[]; approvals: Approval[] }
type StatusF = 'all' | 'draft' | 'in_review' | 'approved'

const ruleStatus = (s: string) =>
  s === 'approved' ? <StatusChip status="good">Approved</StatusChip> : s === 'in_review' ? <StatusChip status="watch">In review</StatusChip> : <StatusChip status="neutral">Draft</StatusChip>

const RULES_PAGE = 40 // the library adds ~75 message templates

export function Rules() {
  const [status, setStatus] = useState<StatusF>('all')
  const [sel, setSel] = useState<Item | null>(null)
  const [creating, setCreating] = useState(false)
  const [find, setFind] = useState('')
  const [shown, setShown] = useState(RULES_PAGE)
  const list = useQuery({ queryKey: ['platform', 'rules', status], queryFn: () => api<{ counts: Record<StatusF, number>; items: Item[] }>(`/platform/rules?status=${status}`) })
  const current = sel ?? list.data?.items.find((i) => i.kind === 'template' && i.status === 'in_review') ?? list.data?.items[0]
  return (
    <div className="space-y-5">
      <PageTitle title="Rules and templates" subtitle="Versioned, approved by a person" actions={<Button icon={FilePlus2} onClick={() => setCreating(true)}>New draft</Button>} />
      {list.data && <Tabs value={status} onChange={(v) => { setStatus(v); setSel(null) }} items={[
        { value: 'all', label: 'All', count: list.data.counts.all }, { value: 'draft', label: 'Draft', count: list.data.counts.draft },
        { value: 'in_review', label: 'In review', count: list.data.counts.in_review }, { value: 'approved', label: 'Approved', count: list.data.counts.approved }]} />}
      <Async q={list}>{(d) => d.items.length === 0 ? <Card><EmptyState icon={BookText} title="Nothing here" /></Card> : (
        <div className="grid gap-5 xl:grid-cols-[420px_minmax(0,1fr)]">
          <div className="space-y-2">
            {d.items.length > 12 && <div className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-text3" /><Input className="pl-9" placeholder="Find by name or module" value={find} onChange={(e) => { setFind(e.target.value); setShown(RULES_PAGE) }} /></div>}
            {(() => { const hits = d.items.filter((i) => !find || `${i.name} ${i.key} ${(moduleName[asModule(i.module)] ?? i.module)}`.toLowerCase().includes(find.toLowerCase())); return (<>
            {hits.length === 0 && <p className="py-4 text-center text-[13px] text-text3">Nothing matches</p>}
            {hits.slice(0, shown).map((i) => {
              const on = current?.id === i.id
              return (
                <button key={i.id} onClick={() => setSel(i)}
                  className={clsx('flex w-full cursor-pointer items-center gap-3 rounded-lg border bg-white p-3 text-left transition', on ? 'border-cobalt ring-2 ring-cobalt/15' : 'border-line hover:border-strong-line')}>
                  <ModuleIcon module={i.module} size={40} />
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-semibold">{i.name}</div>
                    <div className="mt-0.5 flex items-center gap-2 text-[12.5px] text-text3">
                      {i.kind === 'pack' ? <ListChecks className="size-3.5" /> : <Languages className="size-3.5" />}
                      {i.kind === 'pack' ? 'Rule pack' : 'Wording'}
                      <span className="rounded-md bg-mist px-1.5 font-semibold text-text2">v{i.version}</span>
                      {i.languages && <span>{i.languages.length} languages</span>}
                    </div>
                  </div>
                  {ruleStatus(i.status)}
                </button>
              )
            })}
            {hits.length > shown && <div className="flex items-center justify-center gap-3 pt-1 text-[13px] text-text3">Showing {shown} of {hits.length}<Button variant="secondary" size="sm" onClick={() => setShown(shown + RULES_PAGE)}>Show more</Button></div>}
            </>) })()}
          </div>
          {current && (current.kind === 'template' ? <TemplateDetail id={current.id} /> : <PackDetail id={current.id} />)}
        </div>
      )}</Async>
      <NewDraft open={creating} onClose={() => setCreating(false)} />
    </div>
  )
}

function useDecide(kind: 'pack' | 'template', id: string) {
  const qc = useQueryClient()
  const inv = () => qc.invalidateQueries({ queryKey: ['platform'] })
  return {
    approve: useMutation({ mutationFn: () => post(`/platform/rules/${kind}/${id}/approve`, {}), onSuccess: inv }),
    back: useMutation({ mutationFn: (reason: string) => post(`/platform/rules/${kind}/${id}/send-back`, { reason }), onSuccess: inv }),
    submit: useMutation({ mutationFn: () => post(`/platform/rules/${kind}/${id}/submit`), onSuccess: inv }),
  }
}

function DecisionBar({ kind, id, status, version, approvals }: { kind: 'pack' | 'template'; id: string; status: string; version: number; approvals: Approval[] }) {
  const { me } = useAuth()
  const d = useDecide(kind, id)
  const [backOpen, setBackOpen] = useState(false)
  const [reason, setReason] = useState('')
  const last = [...approvals].reverse().find((a) => a.decision === 'approved' && a.decided_as_role !== 'Doctor')
  if (status === 'approved') return <ApprovalBar who="" role="" primary="" onPrimary={() => {}} done={{ by: last?.by ?? 'Operations lead', at: last ? fmtDate(last.decided_at) : `version ${version}` }} />
  if (status === 'draft') return <Card className="flex items-center gap-3 px-5 py-3.5"><GitBranch className="size-5 text-text3" /><span className="flex-1 text-[14px]">Draft, version {version}</span><Button icon={Send} loading={d.submit.isPending} onClick={() => d.submit.mutate()}>Send for review</Button></Card>
  return (
    <>
      <IfCan module="platform" waitingFor="an administrator">
        <ApprovalBar who={me?.full_name ?? ''} role="Operations lead" primary={`Approve version ${version}`} loading={d.approve.isPending}
          onPrimary={() => d.approve.mutate()} onSendBack={() => setBackOpen(true)} />
      </IfCan>
      <Modal open={backOpen} onClose={() => setBackOpen(false)} title="Send back"
        footer={<Button variant="danger" disabled={!reason} loading={d.back.isPending} onClick={() => d.back.mutate(reason, { onSuccess: () => setBackOpen(false) })}>Send back</Button>}>
        <Field label="Why?"><Textarea autoFocus value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      </Modal>
    </>
  )
}

const LANGS = [{ value: 'bn', label: 'বাংলা' }, { value: 'en', label: 'English' }, { value: 'hi', label: 'हिंदी' }] as const

function TemplateDetail({ id }: { id: string }) {
  const [lang, setLang] = useState<'en' | 'bn' | 'hi'>('bn')
  const q = useQuery({ queryKey: ['platform', 'template', id, lang], queryFn: () => api<TemplateD>(`/platform/rules/template/${id}?language=${lang}`) })
  return (
    <Async q={q}>{(t) => {
      const m = asModule(t.module), hex = moduleTheme[m].hex
      const stepIdx = t.steps.filter((s) => s.done).length
      return (
        <div className="space-y-4">
          <Card className="p-5">
            <div className="flex flex-wrap items-center gap-3">
              <ModuleIcon module={t.module} size={46} />
              <div className="min-w-0 flex-1"><div className="text-[13px] font-semibold" style={{ color: hex }}>{moduleName[m]} · wording</div><h2 className="text-[22px] leading-7">{t.name}</h2></div>
              {ruleStatus(t.status)}
              <Segment value={lang} onChange={setLang} items={[...LANGS]} />
            </div>
            <div className="mt-5 grid items-stretch gap-3 md:grid-cols-[1fr_auto_1fr]">
              <div className="rounded-lg border border-line bg-mist p-4">
                <div className="mb-2 text-[12px] font-semibold text-text3">BEFORE · v{t.compare.before_version ?? '—'}</div>
                <p className="text-[16px] leading-7 text-text2">{t.compare.before ?? '—'}</p>
              </div>
              <ArrowRight className="hidden size-6 self-center text-text3 md:block" />
              <div className="rounded-lg p-4" style={{ background: moduleTheme[m].tint, border: `2px solid ${hex}` }}>
                <div className="mb-2 text-[12px] font-semibold" style={{ color: hex }}>AFTER · v{t.compare.after_version}</div>
                <p className="text-[16px] leading-7 font-medium">{t.compare.after ?? '—'}</p>
              </div>
            </div>
            {lang !== 'en' && t.compare.gloss && <p className="mt-3 flex items-start gap-2 text-[13.5px] text-text2"><Languages className="mt-0.5 size-4 shrink-0" />{t.compare.gloss}</p>}
          </Card>
          <Card className="p-5">
            <div className="mb-3 text-[14px] font-semibold">Two-step approval</div>
            <Steps steps={[...t.steps.map((s) => s.label), 'Live']} current={stepIdx} color={m} />
            <div className="mt-3 flex flex-wrap gap-2">
              {t.approvals.map((a, i) => (
                <span key={i} className="inline-flex items-center gap-2 rounded-full bg-mist py-1 pl-1 pr-3 text-[13px]"><Avatar name={a.by} size={24} /><b>{a.by}</b>{a.decision.replace('_', ' ')}{a.decided_as_role && <span className="text-text3">as {a.decided_as_role}</span>}</span>
              ))}
            </div>
          </Card>
          <Card className="p-5">
            <div className="mb-3 text-[14px] font-semibold">Versions</div>
            <div className="flex flex-wrap gap-2">
              {t.versions.map((v) => (
                <span key={v.version_no} className={clsx('inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-[13px]', v.approved_at ? 'border-good/30 bg-good-bg text-good' : 'border-watch/30 bg-watch-bg text-watch')}>
                  {v.approved_at ? <CheckCircle2 className="size-3.5" /> : <GitBranch className="size-3.5" />}<b>v{v.version_no}</b>{fmtDate(v.approved_at ?? v.created_at)}
                </span>
              ))}
            </div>
          </Card>
          <DecisionBar kind="template" id={t.id} status={t.status} version={t.compare.after_version ?? 1} approvals={t.approvals} />
        </div>
      )
    }}</Async>
  )
}

function PackDetail({ id }: { id: string }) {
  const q = useQuery({ queryKey: ['platform', 'pack', id], queryFn: () => api<PackD>(`/platform/rules/pack/${id}`) })
  return (
    <Async q={q}>{(p) => {
      const m = asModule(p.module), hex = moduleTheme[m].hex
      const latest = p.versions[0]
      return (
        <div className="space-y-4">
          <Card className="p-5">
            <div className="flex flex-wrap items-center gap-3">
              <ModuleIcon module={p.module} size={46} />
              <div className="min-w-0 flex-1"><div className="text-[13px] font-semibold" style={{ color: hex }}>{moduleName[m]} · rule pack</div><h2 className="text-[22px] leading-7">{p.name}</h2></div>
              {ruleStatus(p.status)}
            </div>
            {latest && (
              <div className="mt-4 grid gap-2 sm:grid-cols-2">
                {Object.entries(latest.definition).map(([k, v]) => (
                  <div key={k} className="flex items-center gap-2.5 rounded-lg bg-mist px-3 py-2.5">
                    <Settings2 className="size-4 shrink-0" style={{ color: hex }} />
                    <span className="text-[13px] text-text3">{k.replace(/_/g, ' ')}</span>
                    <span className="ml-auto truncate text-[13px] font-semibold">{typeof v === 'object' ? Object.entries(v as object).map(([a, b]) => `${a} ${Array.isArray(b) ? b.join(', ') : typeof b === 'object' ? Object.values(b as object).join('–') : b}`).join(' · ') : String(v)}</span>
                  </div>
                ))}
              </div>
            )}
          </Card>
          <Card className="p-5">
            <div className="mb-3 text-[14px] font-semibold">Version history</div>
            <ol className="relative space-y-4 border-l-2 border-line pl-5">
              {p.versions.map((v) => (
                <li key={v.id} className="relative">
                  <span className="absolute -left-[29px] top-0.5 inline-flex size-4 items-center justify-center rounded-full ring-4 ring-white" style={{ background: v.approved_at ? '#17A05D' : '#D48806' }} />
                  <div className="flex flex-wrap items-center gap-2 text-[14px]"><b>Version {v.version_no}</b>{v.approved_at ? <StatusChip status="good">Approved</StatusChip> : <StatusChip status="watch">Waiting</StatusChip>}<span className="text-text3 text-[13px]">{fmtDate(v.created_at)}</span></div>
                  <div className="text-[13px] text-text2">{v.change_note}{v.approved_by && ` · approved by ${v.approved_by}`}</div>
                </li>
              ))}
            </ol>
          </Card>
          <DecisionBar kind="pack" id={p.id} status={p.status} version={latest?.version_no ?? 1} approvals={p.approvals} />
        </div>
      )
    }}</Async>
  )
}

function NewDraft({ open, onClose }: { open: boolean; onClose: () => void }) {
  const qc = useQueryClient()
  const [kind, setKind] = useState<'pack' | 'template'>('template')
  const [module, setModule] = useState('aftercare')
  const [name, setName] = useState('')
  const [body, setBody] = useState('')
  const make = useMutation({
    mutationFn: () => post('/platform/rules', { kind, module, name, key: name.toLowerCase().replace(/[^a-z0-9]+/g, '_'), bodies: kind === 'template' ? { en: body } : undefined, definition: kind === 'pack' ? {} : undefined }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['platform', 'rules'] }); setName(''); setBody(''); onClose() },
  })
  return (
    <Modal open={open} onClose={onClose} title="New draft" footer={<Button icon={FilePlus2} disabled={!name} loading={make.isPending} onClick={() => make.mutate()}>Create draft</Button>}>
      <div className="space-y-4">
        <Segment value={kind} onChange={setKind} items={[{ value: 'template', label: 'Wording template' }, { value: 'pack', label: 'Rule pack' }]} />
        <Field label="Module"><Select value={module} onChange={(e) => setModule(e.target.value)}>{Object.entries(moduleName).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></Field>
        <Field label="Name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
        {kind === 'template' && <Field label="English wording"><Textarea value={body} onChange={(e) => setBody(e.target.value)} /></Field>}
        {make.error && <p className="text-critical text-[14px]">{make.error.message}</p>}
      </div>
    </Modal>
  )
}
