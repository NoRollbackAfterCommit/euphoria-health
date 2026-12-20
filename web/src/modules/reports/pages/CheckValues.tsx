import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCheck, FileWarning, FlaskConical, Hash, HelpCircle, Layers, Pencil, ScanLine, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  ApprovalBar, Async, Avatar, Button, Card, Chip, DocumentPreview, Field, Input, LocalAIBadge, Modal, PageTitle, SourceChip, StatusChip, Textarea, clsx,
} from '../../../components/ui'
import { useResetOn } from '../../../lib/hooks'
import { api, patch, post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { fmtTime } from '../../../lib/format'
import { Fact, FlagChip, ReportStatusChip, SOURCE_ICON, VIOLET, who, type ReportDetail, type Result } from '../lib'

export function CheckValues() {
  const { id = '' } = useParams()
  const q = useQuery({ queryKey: ['reports', 'report', id], queryFn: () => api<ReportDetail>(`/reports/${id}`) })
  return <Async q={q}>{(r) => <Checker r={r} />}</Async>
}

function Checker({ r }: { r: ReportDetail }) {
  const { me, hasRole } = useAuth()
  const qc = useQueryClient()
  const nav = useNavigate()
  const [filter, setFilter] = useState<'all' | 'unsure' | number>('all')
  const [sel, setSel] = useState<string | undefined>(r.results.find((x) => x.needs_check)?.id ?? r.results[0]?.id)
  const [edits, setEdits] = useState<Record<string, string>>({})
  const [wrong, setWrong] = useState(false)
  const [reason, setReason] = useState('')
  const selected = r.results.find((x) => x.id === sel)
  const [page, setPage] = useState(selected?.page_no ?? 1)
  useResetOn([selected?.page_no], () => { if (selected?.page_no) setPage(selected.page_no) })

  const refresh = () => qc.invalidateQueries({ queryKey: ['reports'] })
  const save = useMutation({
    mutationFn: async () => { for (const [rid, v] of Object.entries(edits)) await patch(`/reports/results/${rid}`, { value_text: v }) },
  })
  const confirm = useMutation({
    mutationFn: async () => { await save.mutateAsync(); return post<{ status: string }>(`/reports/${r.id}/confirm`) },
    onSuccess: (res) => { refresh(); nav(res.status === 'on_hold' ? '/reports/holds' : `/reports/${r.id}/explanation`) },
  })
  const wrongPdf = useMutation({ mutationFn: () => post(`/reports/${r.id}/wrong-pdf`, { reason }), onSuccess: () => { refresh(); nav('/reports') } })

  const pages = Array.from({ length: r.page_count }, (_, i) => i + 1)
  const shown = r.results.filter((x) => filter === 'all' || (filter === 'unsure' ? x.needs_check : x.page_no === filter))
  const unsureLeft = r.results.filter((x) => x.needs_check && !edits[x.id]).length
  const SrcI = SOURCE_ICON[r.source] ?? ScanLine
  const done = r.status !== 'needs_check' && r.status !== 'reading'

  return (
    <div className="space-y-5 pb-4">
      <PageTitle back={{ to: '/reports', label: 'report queue' }} title="Check the values" actions={<><LocalAIBadge label="Read on this server" /></>} />

      <Card className="flex flex-wrap items-center gap-4 p-4">
        <Avatar name={r.patient.name} size={48} />
        <div className="min-w-[180px] flex-1">
          <div className="text-[19px] font-semibold leading-7">{r.patient.name} <span className="text-[14px] text-text3">{who(r.patient)}</span></div>
          <div className="text-[13.5px] text-text2">{r.panel}</div>
        </div>
        <div className="grid flex-[2] grid-cols-2 gap-2 md:grid-cols-4">
          <Fact icon={FlaskConical} label="Values" value={r.counts.total} />
          <Fact icon={HelpCircle} label="Check this" value={r.counts.unsure} color="#D48806" />
          <Fact icon={TriangleAlert} label="Outside range" value={r.counts.outside} color="#B5527A" />
          <Fact icon={SrcI} label={r.source_label} value={fmtTime(r.received_at)} color="#3A7CC0" />
        </div>
        <ReportStatusChip status={r.status} />
      </Card>

      {r.status === 'reading' ? (
        <Card className="flex items-center gap-3 p-6"><ScanLine className="size-6 animate-pulse text-[#7A5AC8]" /><b>The reader is still reading this report.</b></Card>
      ) : (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,420px)_minmax(0,1fr)]">
          <div className="space-y-3 lg:sticky lg:top-0 lg:self-start">
            <div className="flex items-center gap-2">
              <Layers className="size-4 text-text3" /><span className="text-[13px] font-semibold text-text2">Original report</span>
              <div className="ml-auto flex gap-1">{pages.map((p) => <Chip key={p} color="reports" active={page === p} onClick={() => setPage(p)}>p. {p}</Chip>)}</div>
            </div>
            <DocumentPreview title={`${r.lab_report_no} · page ${page} of ${r.page_count}`} lines={16}
              highlight={selected && selected.page_no === page ? (selected.line ?? 4) : undefined} color={selected?.needs_check ? '#D48806' : VIOLET} />
            {selected && (
              <Card className="flex items-center gap-3 p-3" style={{ borderColor: selected.needs_check ? '#D48806' : VIOLET }}>
                <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: selected.needs_check ? '#D48806' : VIOLET }}><Hash className="size-4" /></span>
                <div className="min-w-0 flex-1 leading-tight">
                  <div className="font-semibold">{selected.test}: {edits[selected.id] ?? selected.value} {selected.unit}</div>
                  <div className="truncate text-[12.5px] text-text3">{selected.reason ?? `Read with ${Math.round((selected.confidence ?? 0) * 100)}% confidence`}</div>
                </div>
              </Card>
            )}
          </div>

          <Card className="p-4">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <Chip color="reports" active={filter === 'all'} onClick={() => setFilter('all')}>All {r.counts.total}</Chip>
              <Chip color="reports" icon={HelpCircle} active={filter === 'unsure'} onClick={() => setFilter('unsure')}>Check this {r.counts.unsure}</Chip>
              {pages.length > 1 && pages.map((p) => <Chip key={p} color="reports" active={filter === p} onClick={() => setFilter(p)}>Page {p}</Chip>)}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-[14px]">
                <thead><tr className="text-left text-[12.5px] text-text3">
                  {['Test', 'Value', 'Range', 'Flag', 'Read from'].map((h) => <th key={h} className="border-b border-line px-2 py-2 font-semibold">{h}</th>)}
                </tr></thead>
                <tbody>
                  {shown.map((x) => <ValueRow key={x.id} x={x} active={x.id === sel} onSelect={() => setSel(x.id)} edit={edits[x.id]}
                    onEdit={(v) => setEdits((e) => ({ ...e, [x.id]: v }))} locked={done} />)}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {!done && r.status !== 'reading' && (
        <>
          {unsureLeft > 0 && (
            <div className="flex items-center gap-2 rounded-lg bg-watch-bg px-4 py-2.5 text-[13.5px] text-watch">
              <AlertTriangle className="size-4" />{unsureLeft} reading{unsureLeft > 1 ? 's' : ''} still say Check this. Confirming accepts them as shown.
            </div>
          )}
          <div className="flex justify-end"><Button variant="ghost" icon={FileWarning} onClick={() => setWrong(true)}>Report a wrong PDF</Button></div>
          <ApprovalBar who={me?.full_name ?? ''} role={hasRole('pathologist') ? 'Pathologist' : hasRole('lab_manager') ? 'Lab manager' : 'Lab technician'} primary={`Confirm ${r.counts.total} values`} primaryIcon={CheckCheck}
            loading={confirm.isPending} onPrimary={() => confirm.mutate()} />
        </>
      )}
      {done && r.checked_by && <ApprovalBar who="" role="" primary="" onPrimary={() => {}} done={{ by: r.checked_by, at: fmtTime(r.checked_at) }} />}

      <Modal open={wrong} onClose={() => setWrong(false)} title="Report a wrong PDF" footer={<>
        <Button variant="secondary" onClick={() => setWrong(false)}>Cancel</Button>
        <Button variant="danger" icon={FileWarning} loading={wrongPdf.isPending} onClick={() => wrongPdf.mutate()}>Take out of the queue</Button></>}>
        <Field label="What is wrong?"><Textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Another patient's report, a page missing…" /></Field>
      </Modal>
    </div>
  )
}

function ValueRow({ x, active, onSelect, edit, onEdit, locked }: { x: Result; active: boolean; onSelect: () => void; edit?: string; onEdit: (v: string) => void; locked: boolean }) {
  const [editing, setEditing] = useState(false)
  return (
    <tr onClick={onSelect} className={clsx('cursor-pointer border-b border-line last:border-0 transition', active ? 'bg-[#F6F4FB]' : 'hover:bg-mist',
      x.needs_check && !edit && 'shadow-[inset_3px_0_0_#D48806]')}>
      <td className="px-2 py-2.5 font-semibold">{x.test}</td>
      <td className="px-2 py-2.5">
        {editing || (x.needs_check && !locked) ? (
          <div className="w-24"><Input className="h-8 text-[14px] border-[#D48806]" value={edit ?? x.value} onChange={(e) => onEdit(e.target.value)} onClick={(e) => e.stopPropagation()} /></div>
        ) : (
          <span className="inline-flex items-center gap-1.5">
            <b className={clsx(x.flag !== 'normal' && x.flag !== 'unknown' && 'text-[#8E3A5C]')}>{edit ?? x.value}</b>
            <span className="text-[12.5px] text-text3">{x.unit}</span>
            {!locked && <button className="opacity-40 hover:opacity-100 cursor-pointer" title="Type over" onClick={(e) => { e.stopPropagation(); setEditing(true) }}><Pencil className="size-3.5" /></button>}
            {x.corrected && <StatusChip status="info">Corrected</StatusChip>}
          </span>
        )}
      </td>
      <td className="px-2 py-2.5 text-[13px] text-text2 whitespace-nowrap">{x.range_text}</td>
      <td className="px-2 py-2.5"><FlagChip flag={x.flag} /></td>
      <td className="px-2 py-2.5">
        {x.needs_check && !edit ? <StatusChip status="watch" icon={HelpCircle}>Check this</StatusChip> : <SourceChip onClick={onSelect}>Page {x.page_no ?? 1}</SourceChip>}
      </td>
    </tr>
  )
}
