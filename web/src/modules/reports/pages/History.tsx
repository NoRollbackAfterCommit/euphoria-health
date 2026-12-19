import { useQuery } from '@tanstack/react-query'
import { ArrowDownRight, ArrowUpRight, CheckCircle2, Eye, Gauge, Search, Sparkles, Zap } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { BandTrend } from '../../../components/charts'
import { Async, Avatar, Card, Chip, EmptyState, Input, PageTitle, SourceChip, StatusChip } from '../../../components/ui'
import { api } from '../../../lib/api'
import { fmtDate } from '../../../lib/format'
import { Fact, LANG_NAME, ReportStatusChip, shortDate, type QueueRow, type ReportStatus } from '../lib'

type Hist = {
  patient: { id: string; name: string; sex: string; mrn: string; language: string; age: number }
  reports: { id: string; status: ReportStatus; at: string; panel: string; tests: number; outside: number; delivery: string | null }[]
  tests: { lab_test_id: string; name: string; unit: string; band: [number | null, number | null]; points: { date: string; value: number; report_id: string }[]
    latest: number; previous: number | null; previous_date: string | null; latest_flag: string; rule: string | null }[]
}
type P = { id: string; name: string; mrn: string; reports: number }

export function History() {
  const { patientId } = useParams()
  const nav = useNavigate()
  const [term, setTerm] = useState('')
  const found = useQuery({ queryKey: ['reports', 'patients', term], queryFn: () => api<P[]>(`/reports/patients${term ? `?q=${encodeURIComponent(term)}` : ''}`) })
  const queue = useQuery({ queryKey: ['reports', 'queue'], queryFn: () => api<QueueRow[]>('/reports/queue'), enabled: !patientId })
  useEffect(() => {
    if (patientId || !queue.data) return
    const first = queue.data.find((r) => r.status === 'needs_check') ?? queue.data[0]
    if (first) nav(`/reports/history/${first.patient.id}`, { replace: true })
  }, [patientId, queue.data, nav])

  return (
    <div className="space-y-5">
      <PageTitle title="Patient history and trends" />
      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-text3" />
        <Input className="pl-9" placeholder="Find another patient" value={term} onChange={(e) => setTerm(e.target.value)} />
        {term && found.data && (
          <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-xl border border-line bg-white shadow-lg">
            {found.data.map((p) => (
              <button key={p.id} className="flex w-full cursor-pointer items-center gap-2 px-3 py-2 text-left hover:bg-mist" onClick={() => { setTerm(''); nav(`/reports/history/${p.id}`) }}>
                <Avatar name={p.name} size={26} /><span className="flex-1 text-[14px]">{p.name}</span><span className="text-[12px] text-text3">{p.reports} reports</span>
              </button>
            ))}
          </div>
        )}
      </div>
      {patientId ? <PatientHistory id={patientId} /> : null}
    </div>
  )
}

function PatientHistory({ id }: { id: string }) {
  const q = useQuery({ queryKey: ['reports', 'history', id], queryFn: () => api<Hist>(`/reports/patients/${id}/history`) })
  const [test, setTest] = useState<string | null>(null)
  return (
    <Async q={q}>{(h) => {
      const t = h.tests.find((x) => x.lab_test_id === test) ?? h.tests.find((x) => x.rule) ?? h.tests[0]
      const band = t && t.band[0] != null && t.band[1] != null ? [t.band[0], t.band[1]] as [number, number] : undefined
      const diff = t && t.previous != null ? +(t.latest - t.previous).toFixed(2) : null
      return (
        <div className="space-y-5">
          <div className="relative overflow-hidden rounded-[20px] bg-gradient-to-br from-[#7c3aed] via-[#8b5cf6] to-[#ec4899] p-5 text-white">
            <div className="flex flex-wrap items-center gap-4">
              <Avatar name={h.patient.name} size={52} />
              <div className="flex-1"><div className="font-heading text-[24px]">{h.patient.name}</div>
                <div className="text-[13.5px] text-white/85">{h.patient.age}, {h.patient.sex} · {h.patient.mrn} · messages in {LANG_NAME[h.patient.language]}</div></div>
              <div className="flex gap-2">
                <span className="rounded-2xl bg-white/20 px-3 py-2 text-center"><b className="block font-heading text-[22px] leading-6">{h.reports.length}</b><span className="text-[12px]">reports</span></span>
                <span className="rounded-2xl bg-white/20 px-3 py-2 text-center"><b className="block font-heading text-[22px] leading-6">{h.tests.length}</b><span className="text-[12px]">tests tracked</span></span>
              </div>
            </div>
          </div>
          <div className="grid gap-5 lg:grid-cols-[360px_minmax(0,1fr)]">
            <Card className="p-4 lg:max-h-[680px] lg:overflow-y-auto">
              <div className="mb-3 font-heading text-[16px]">Reports over time</div>
              <ol className="relative space-y-3 border-l-2 border-[#E9D5FF] pl-5">
                {h.reports.map((r) => {
                  const [ch, st] = (r.delivery ?? ':').split(':')
                  const to = r.status === 'needs_check' ? `/reports/${r.id}/check` : `/reports/${r.id}/explanation`
                  return (
                    <li key={r.id} className="relative">
                      <span className="absolute -left-[27px] top-2 size-3.5 rounded-full border-2 border-white" style={{ background: r.outside ? '#EC4899' : '#22C55E' }} />
                      <Link to={to} className="block rounded-xl px-3 py-2 hover:bg-mist">
                        <div className="flex items-center gap-2"><b className="text-[14px]">{fmtDate(r.at)}</b>
                          <span className="ml-auto">{r.outside ? <StatusChip status="watch">{r.outside} outside</StatusChip> : <StatusChip status="good">All in range</StatusChip>}</span></div>
                        <div className="text-[13px] text-text2">{r.panel}</div>
                        <div className="mt-1 flex items-center gap-2 text-[12.5px] text-text3">
                          {r.status === 'sent' ? <>{st === 'read' ? <Eye className="size-3.5 text-good" /> : <CheckCircle2 className="size-3.5" />}{st === 'read' ? 'Read' : st === 'failed' ? 'Failed' : 'Sent'} on {ch === 'whatsapp' ? 'WhatsApp' : 'the app'}</> : <ReportStatusChip status={r.status} />}
                        </div>
                      </Link>
                    </li>
                  )
                })}
              </ol>
            </Card>
            {t ? (
              <div className="space-y-4">
                <div className="flex flex-wrap gap-2">{h.tests.map((x) => <Chip key={x.lab_test_id} color="reports" active={x.lab_test_id === t.lab_test_id} onClick={() => setTest(x.lab_test_id)}>{x.name}</Chip>)}</div>
                <Card className="p-4">
                  <div className="mb-1 flex items-center gap-2"><b className="flex-1">{t.name} over {t.points.length} reports</b><SourceChip>Confirmed values</SourceChip></div>
                  <BandTrend data={t.points.map((p) => ({ when: shortDate(p.date), value: p.value }))} name={t.name} band={band} height={260} />
                  {band && <div className="text-[12.5px] text-text3"><span className="mr-1 inline-block size-2.5 rounded-sm bg-[#BBF7D0]" />Range on report {band[0]} to {band[1]} {t.unit}</div>}
                </Card>
                <div className="grid gap-3 md:grid-cols-3">
                  <Fact icon={Gauge} label={t.latest_flag} value={`${t.latest} ${t.unit}`} color="#8B5CF6" />
                  <Fact icon={diff != null && diff < 0 ? ArrowDownRight : ArrowUpRight} label={t.previous_date ? `Since ${shortDate(t.previous_date)}` : 'Since last'}
                    value={diff == null ? '—' : `${diff > 0 ? '+' : ''}${diff} ${t.unit}`} color={diff != null && diff < 0 ? '#EC4899' : '#14B8A6'} />
                  <Fact icon={t.rule ? Zap : Sparkles} label="Trend rule" value={t.rule ?? 'Not fired'} color={t.rule ? '#F59E0B' : '#22C55E'} />
                </div>
              </div>
            ) : <Card><EmptyState icon={Gauge} color="reports" title="No repeated tests yet" /></Card>}
          </div>
        </div>
      )
    }}</Async>
  )
}
