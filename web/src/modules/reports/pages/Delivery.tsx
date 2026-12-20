import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertOctagon, CheckCheck, Check, Eye, HandHelping, MessageCircle, RotateCw, Send, Smartphone, XCircle, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { Async, Avatar, Button, Card, Chip, DataTable, EmptyState, Field, Input, Modal, PageTitle, Tabs, type Status, MetaChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { fmtTime } from '../../../lib/format'
import { LANG_NAME, Segments, who, type Patient } from '../lib'

type D = {
  id: string; report_id: string; patient: Patient; panel: string; channel: string; language: string; recipient: string; status: 'queued' | 'sent' | 'delivered' | 'read' | 'failed'
  approved_by: string | null; approved_at: string | null; released: boolean; sent_at: string | null; delivered_at: string | null; read_at: string | null; error: string | null
}
const ST: Record<D['status'], { label: string; status: Status; icon: LucideIcon; color: string }> = {
  queued: { label: 'Queued', status: 'neutral', icon: Send, color: '#94A3B8' },
  sent: { label: 'Sent', status: 'info', icon: Check, color: '#3A7CC0' },
  delivered: { label: 'Delivered', status: 'watch', icon: CheckCheck, color: '#7A5AC8' },
  read: { label: 'Read', status: 'good', icon: Eye, color: '#17A05D' },
  failed: { label: 'Failed', status: 'critical', icon: XCircle, color: '#D92D20' },
}

export function Delivery() {
  const [day, setDay] = useState<'today' | 'yesterday'>('today')
  const [f, setF] = useState<D['status'] | 'all'>('all')
  const [fix, setFix] = useState<D | null>(null)
  const [num, setNum] = useState('')
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['reports', 'deliveries', day], queryFn: () => api<{ counts: Partial<Record<D['status'], number>>; items: D[] }>(`/reports/deliveries/list?day=${day}`) })
  const refresh = () => qc.invalidateQueries({ queryKey: ['reports'] })
  const resend = useMutation({ mutationFn: (v: { id: string; recipient?: string }) => post(`/reports/deliveries/${v.id}/resend`, { recipient: v.recipient ?? null }), onSuccess: () => { setFix(null); refresh() } })
  const hand = useMutation({ mutationFn: (id: string) => post(`/reports/deliveries/${id}/handed-over`), onSuccess: refresh })

  return (
    <div className="space-y-5">
      <PageTitle title={q.data?.counts.failed ? `${q.data.counts.failed} message did not arrive` : 'Delivery log'} subtitle="Every message sent, with who approved it"
        actions={<><Tabs color="reports" value={day} onChange={setDay} items={[{ value: 'today', label: 'Today' }, { value: 'yesterday', label: 'Yesterday' }]} /></>} />
      <Async q={q}>{(d) => {
        const failed = d.items.filter((x) => x.status === 'failed')
        const rows = d.items.filter((x) => f === 'all' || x.status === f)
        return (
          <>
            {failed.map((x) => (
              <div key={x.id} className="flex flex-wrap items-center gap-4 rounded-[10px] border border-[#fecdca] bg-critical-bg p-4">
                <span className="inline-flex size-9 items-center justify-center rounded-lg border border-[#fecdca] bg-white text-critical"><AlertOctagon className="size-[18px]" /></span>
                <div className="min-w-[220px] flex-1">
                  <div className="text-[15px] font-semibold">{x.patient.name} did not get the {x.panel.toLowerCase()}</div>
                  <div className="text-[13.5px] text-text2">{x.error} · {x.recipient}</div>
                </div>
                <Button variant="secondary" icon={HandHelping} loading={hand.isPending} onClick={() => hand.mutate(x.id)}>Handed over</Button>
                <Button variant="secondary" icon={RotateCw} onClick={() => { setNum(x.recipient ?? ''); setFix(x) }}>Correct number</Button>
              </div>
            ))}
            <Card className="space-y-3 p-4">
              <Segments parts={(Object.keys(ST) as D['status'][]).map((k) => ({ label: ST[k].label, value: d.counts[k] ?? 0, color: ST[k].color }))} />
              <div className="flex flex-wrap gap-2">
                <Chip color="reports" active={f === 'all'} onClick={() => setF('all')}>All {d.items.length}</Chip>
                {(['failed', 'sent', 'delivered', 'read'] as const).map((k) => <Chip key={k} color="reports" icon={ST[k].icon} active={f === k} onClick={() => setF(k)}>{ST[k].label} {d.counts[k] ?? 0}</Chip>)}
              </div>
            </Card>
            <Card className="p-2">
              <DataTable rows={rows} rowKey={(x) => x.id} empty={<EmptyState icon={Send} color="reports" title="No messages" />} columns={[
                { key: 'p', header: 'Patient', render: (x) => <div className="flex items-center gap-2.5"><Avatar name={x.patient.name} size={32} /><div className="leading-tight"><b>{x.patient.name}</b><div className="text-[12.5px] text-text3">{who(x.patient)}</div></div></div> },
                { key: 'r', header: 'Report', render: (x) => <span className="text-[13.5px]">{x.panel}</span> },
                { key: 'c', header: 'Sent by', render: (x) => (
                  <span className="inline-flex items-center gap-1.5 text-[13px]">
                    <span title={x.channel === 'whatsapp' ? 'WhatsApp' : 'Text message'} className={`inline-flex size-7 items-center justify-center rounded-lg border ${x.channel === 'whatsapp' ? 'border-[#BFE8CF] bg-[#EDF8F1] text-[#146C3A]' : 'border-[#DAD1F0] bg-reports-100 text-reports-700'}`}>{x.channel === 'whatsapp' ? <MessageCircle className="size-4" /> : <Smartphone className="size-4" />}</span>
                    {LANG_NAME[x.language] ?? '—'}
                  </span>) },
                { key: 'a', header: 'Approved by', render: (x) => x.approved_by ? <div className="leading-tight text-[13px]"><b>{x.approved_by}</b><div className="text-text3">{x.released ? 'Released' : 'Approved'} {fmtTime(x.approved_at)}</div></div> : '—' },
                { key: 's', header: 'Status', render: (x) => <MetaChip m={ST[x.status]} /> },
                { key: 'w', header: 'What happened', render: (x) => <span className="text-[13px] text-text2">{x.error ?? (x.read_at ? `Read at ${fmtTime(x.read_at)}` : x.delivered_at ? 'Not opened yet' : 'Waiting to confirm')}</span> },
                { key: 'x', header: '', className: 'text-right', render: (x) => <Button size="sm" variant="ghost" icon={RotateCw} onClick={() => resend.mutate({ id: x.id })}>Resend</Button> },
              ]} />
            </Card>
            <p className="text-[12.5px] text-text3">Resending uses the same approved message; it is never rewritten.</p>
          </>
        )
      }}</Async>
      <Modal open={!!fix} onClose={() => setFix(null)} title="Correct the number and resend" footer={<Button icon={Send} loading={resend.isPending} onClick={() => fix && resend.mutate({ id: fix.id, recipient: num })}>Resend</Button>}>
        <Field label={`WhatsApp number for ${fix?.patient.name}`} help="Check the number with the patient first."><Input value={num} onChange={(e) => setNum(e.target.value)} /></Field>
      </Modal>
    </div>
  )
}
