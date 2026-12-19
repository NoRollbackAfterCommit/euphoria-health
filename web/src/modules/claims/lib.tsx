/** Shared types and visual helpers for Claims. */
import {
  AlertOctagon, Bed, CalendarClock, CheckCircle2, CircleDashed, FileQuestion, FileX2, GitCompareArrows, Hospital, Landmark, ReceiptIndianRupee, ScanEye, Stethoscope,
  type LucideIcon,
} from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { Avatar, Card, DocumentPreview, Loading, Modal, SourceChip, Steps, clsx, type Status, MetaChip } from '../../components/ui'
import { api } from '../../lib/api'
import { fmtDate, fmtDateTime } from '../../lib/format'


export type Readiness = 'not_ready' | 'needs_fixes' | 'ready'
export type Header = {
  id: string; status: string; readiness: Readiness; readiness_word: string
  patient: { id: string; name: string; age: number; sex: string; mrn: string }
  ward: string | null; ward_code: string | null; bed: string | null; doctor: string | null
  scheme: { id: string; name: string; kind: string; payer_kind: string }
  package: { id: string; name: string; code: string; rate: string; specialty: string }
  card_or_policy_no: string | null; expected_discharge_on: string | null; discharge_today: boolean; owner: string | null
  approved_by: string | null; approved_at: string | null; payer_reference: string | null; submitted_at: string | null; admitted_at: string | null
  step: number; steps: string[]
}

export const READY: Record<Readiness, { label: string; status: Status; icon: LucideIcon; color: string }> = {
  not_ready: { label: 'Not ready', status: 'critical', icon: AlertOctagon, color: '#F43F5E' },
  needs_fixes: { label: 'Needs fixes', status: 'watch', icon: CircleDashed, color: '#F59E0B' },
  ready: { label: 'Ready', status: 'good', icon: CheckCircle2, color: '#22C55E' },
}

export function ReadyChip({ r }: { r: Readiness }) {
  const x = READY[r]
  return <MetaChip m={x} />
}

export const KIND: Record<string, { label: string; icon: LucideIcon; color: string }> = {
  missing_document: { label: 'Missing', icon: FileX2, color: '#F43F5E' },
  unreadable: { label: 'Unreadable', icon: ScanEye, color: '#EC4899' },
  mismatch: { label: 'Does not match', icon: GitCompareArrows, color: '#8B5CF6' },
  bill_outside_package: { label: 'Outside package', icon: ReceiptIndianRupee, color: '#F97316' },
  other: { label: 'Other', icon: FileQuestion, color: '#64748B' },
}

export function SchemeChip({ s }: { s: Header['scheme'] }) {
  const gov = s.payer_kind === 'government'
  return (
    <span className={clsx('inline-flex h-6 items-center gap-1 rounded-full px-2.5 text-[12px] font-semibold', gov ? 'bg-[#E0F2FE] text-[#0369a1]' : 'bg-[#FCE7F3] text-[#be185d]')}>
      {gov ? <Landmark className="size-3.5" /> : <Hospital className="size-3.5" />}{s.name}
    </span>
  )
}

export function dischargeLabel(h: Pick<Header, 'expected_discharge_on' | 'discharge_today'>) {
  if (!h.expected_discharge_on) return '—'
  if (h.discharge_today) return 'Today'
  const d = new Date(h.expected_discharge_on)
  const t = new Date(); t.setHours(0, 0, 0, 0)
  const diff = Math.round((d.getTime() - t.getTime()) / 86400000)
  if (diff === 1) return 'Tomorrow'
  return fmtDate(h.expected_discharge_on)
}

/** Patient + package card with the claim stage stepper and the sub-pages of one claim. */
export function ClaimHeader({ h }: { h: Header }) {
  const links = [
    { to: `/claims/${h.id}`, label: 'Claim file', end: true },
    { to: `/claims/${h.id}/check`, label: 'Readiness check' },
    { to: `/claims/${h.id}/bill`, label: 'Bill check' },
    { to: `/claims/approve/${h.id}`, label: 'Approve' },
  ]
  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center gap-4 bg-gradient-to-r from-[#fff7ed] via-[#fffbeb] to-white p-4">
        <Avatar name={h.patient.name} size={50} />
        <div className="min-w-[200px] flex-1">
          <div className="flex flex-wrap items-center gap-2"><span className="font-heading text-[21px]">{h.patient.name}, {h.patient.age}</span><ReadyChip r={h.readiness} /></div>
          <div className="mt-0.5 flex flex-wrap items-center gap-3 text-[13px] text-text2">
            <span className="inline-flex items-center gap-1"><Bed className="size-3.5" />{h.ward}, bed {h.bed}</span>
            {h.doctor && <span className="inline-flex items-center gap-1"><Stethoscope className="size-3.5" />{h.doctor}</span>}
          </div>
        </div>
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          <Mini label="Scheme"><SchemeChip s={h.scheme} /></Mini>
          <Mini label="Package"><span className="line-clamp-1 max-w-[180px] text-[13px] font-semibold" title={h.package.name}>{h.package.name}</span></Mini>
          <Mini label="Code"><span className="text-[13px] font-semibold text-[#b45309]">{h.package.code}</span></Mini>
          <Mini label="Discharge"><span className={clsx('inline-flex items-center gap-1 text-[13px] font-semibold', h.discharge_today && 'text-critical')}><CalendarClock className="size-3.5" />{dischargeLabel(h)}</span></Mini>
        </div>
      </div>
      <div className="border-t border-line px-4 pb-3 pt-4"><Steps steps={h.steps} current={h.step} color="claims" /></div>
      <div className="flex gap-1 overflow-x-auto border-t border-line bg-mist/60 px-3 py-2">
        {links.map((l, i) => (
          <NavLink key={l.to} to={l.to} end={l.end}
            className={({ isActive }) => clsx('inline-flex h-8 items-center gap-1.5 rounded-lg px-3 text-[13px] font-semibold transition',
              isActive ? 'bg-[#F59E0B] text-white' : 'text-text2 hover:bg-white')}>
            <span className="inline-flex size-5 items-center justify-center rounded-full bg-black/10 text-[11px]">{i + 1}</span>{l.label}
          </NavLink>
        ))}
      </div>
    </Card>
  )
}

function Mini({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className="rounded-xl bg-white/80 px-3 py-1.5 ring-1 ring-line"><div className="text-[11px] font-medium text-text3">{label}</div>{children}</div>
}

const WHO_COLOR: Record<string, string> = {
  'Ward nurse': '#EC4899', 'Insurance desk': '#F59E0B', Billing: '#F97316', 'Treating doctor': '#0EA5E9', Radiology: '#8B5CF6',
  Surgeon: '#14B8A6', Anaesthetist: '#22C55E', Laboratory: '#2545F5', Pathology: '#6366F1', 'Cath lab': '#F43F5E', 'Eye OPD': '#0EA5E9',
}
export function WhoChip({ who }: { who: string }) {
  const c = WHO_COLOR[who] ?? '#64748B'
  return <span className="inline-flex h-6 items-center gap-1.5 rounded-full px-2.5 text-[12px] font-semibold whitespace-nowrap" style={{ background: `${c}1A`, color: c }}>
    <span className="size-2 rounded-full" style={{ background: c }} />{who}</span>
}

/** A short green confirmation line that fades after a few seconds. */
export function Flash({ msg, tone = 'good' }: { msg: string | null; tone?: 'good' | 'bad' }) {
  if (!msg) return null
  return (
    <div className={clsx('animate-rise flex items-center gap-2 rounded-xl px-4 py-2.5 text-[14px] font-semibold',
      tone === 'good' ? 'bg-good-bg text-[#0c7a4d]' : 'bg-critical-bg text-critical')}>
      {tone === 'good' ? <CheckCircle2 className="size-4.5" /> : <AlertOctagon className="size-4.5" />}{msg}
    </div>
  )
}

type DocView = { id: string; label: string; quality: string; pages: number; source: string; uploaded_by: string | null; received_at: string
  fields: { field_key: string; label: string; value_text: string; page_no: number; line: number | null; needs_check: boolean }[] }

/** A claim document with the values read from it; click a value to see where it sits on the page. */
export function DocModal({ id, onClose, highlightKey }: { id: string | null; onClose: () => void; highlightKey?: string }) {
  const q = useQuery({ queryKey: ['claims', 'doc', id], enabled: !!id, queryFn: () => api<DocView>(`/claims/documents/${id}`) })
  const [sel, setSel] = useState<string | undefined>(highlightKey)
  const f = q.data?.fields.find((x) => x.field_key === sel)
  return (
    <Modal open={!!id} onClose={onClose} wide title={q.data?.label ?? 'Document'}>
      {q.isLoading || !q.data ? <Loading /> : (
        <div className="grid gap-4 md:grid-cols-[1.2fr_1fr]">
          <div className={clsx(q.data.quality !== 'ok' && 'blur-[1.5px]')}><DocumentPreview title={`${q.data.label} · p. ${f?.page_no ?? 1} of ${q.data.pages}`} highlight={f?.line ?? undefined} color="#F59E0B" /></div>
          <div className="space-y-2">
            <div className="flex flex-wrap gap-2 text-[12.5px]">
              <span className={clsx('rounded-full px-2.5 py-1 font-semibold', q.data.quality === 'ok' ? 'bg-good-bg text-[#0c7a4d]' : 'bg-critical-bg text-critical')}>{q.data.quality === 'ok' ? 'Clear photo' : 'Hard to read'}</span>
              <span className="rounded-full bg-mist px-2.5 py-1">{q.data.pages} pages</span>
              <span className="rounded-full bg-mist px-2.5 py-1">{q.data.uploaded_by ?? q.data.source} · {fmtDateTime(q.data.received_at)}</span>
            </div>
            <div className="text-[12px] font-semibold uppercase tracking-wide text-text3">Values read</div>
            {q.data.fields.length === 0 && <div className="text-[13px] text-text3">No values read from this document.</div>}
            {q.data.fields.map((x) => (
              <button key={x.field_key + x.page_no} onClick={() => setSel(x.field_key)}
                className={clsx('flex w-full items-center gap-2 rounded-xl border px-3 py-2 text-left', sel === x.field_key ? 'border-[#F59E0B] bg-[#FFFBEB]' : 'border-line')}>
                <span className="flex-1 text-[13px] text-text2">{x.label}</span><b className="text-[14px]">{x.value_text}</b>
                <SourceChip>p. {x.page_no}</SourceChip>
              </button>
            ))}
          </div>
        </div>
      )}
    </Modal>
  )
}
