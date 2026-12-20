import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarCheck, CalendarClock, CalendarPlus, CalendarX, PhoneCall } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Async, Avatar, Button, Card, Chip, EmptyState, Field, Input, Modal, PageTitle, Select, SourceChip, MetaChip } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { type Patient } from '../lib'

type F = { id: string; due_on: string; status: 'missed' | 'to_book' | 'confirmed'; source: string | null; how: string | null; enrolment_id: string; condition: string; department: string; patient: Patient }
type Res = { counts: Record<string, number>; departments: string[]; items: F[] }
const META = {
  missed: { label: 'Missed', icon: CalendarX, hex: '#D92D20', tint: '#FBEFEF', action: 'Call and rebook', status: 'critical' as const },
  to_book: { label: 'To book', icon: CalendarPlus, hex: '#D48806', tint: '#FBF4EA', action: 'Offer a date', status: 'watch' as const },
  confirmed: { label: 'Confirmed', icon: CalendarCheck, hex: '#17A05D', tint: '#EEF6F0', action: 'Move the visit', status: 'good' as const },
}

export function FollowUps() {
  const nav = useNavigate()
  const [state, setState] = useState<string>('all')
  const [dept, setDept] = useState('')
  const [book, setBook] = useState<F | null>(null)
  const q = useQuery({ queryKey: ['aftercare', 'follow-ups'], queryFn: () => api<Res>('/aftercare/follow-ups') })
  return (
    <div className="space-y-5">
      <PageTitle title="Follow-up appointments" subtitle="Missed first, then visits still to book" />
      <Async q={q}>{(d) => {
        const items = d.items.filter((i) => (state === 'all' || i.status === state) && (!dept || i.department === dept))
        return (
          <>
            <div className="flex flex-wrap items-center gap-3">
              {(['missed', 'to_book', 'confirmed'] as const).map((k) => {
                const m = META[k]
                const on = state === k
                return (
                  <button key={k} type="button" onClick={() => setState(on ? 'all' : k)}
                    className="flex min-w-[150px] cursor-pointer items-center gap-3 rounded-lg border-2 p-3 transition"
                    style={{ borderColor: on ? m.hex : '#E4E7EC', background: on ? m.tint : '#fff' }}>
                    <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white" style={{ color: m.hex }}><m.icon className="size-[18px]" /></span>
                    <span className="text-left"><span className="block text-[19px] font-semibold leading-7">{d.counts[k] ?? 0}</span><span className="text-[12.5px] text-text3">{m.label}</span></span>
                  </button>
                )
              })}
              <div className="ml-auto w-56"><Select value={dept} onChange={(e) => setDept(e.target.value)}><option value="">All departments</option>{d.departments.map((x) => <option key={x}>{x}</option>)}</Select></div>
            </div>
            {items.length === 0 ? <EmptyState color="aftercare" icon={CalendarCheck} title="Nothing in this view" /> : (
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                {items.map((f) => {
                  const m = META[f.status]
                  const dt = new Date(f.due_on)
                  return (
                    <Card key={f.id} className="flex gap-3 p-4" style={{ borderLeft: `5px solid ${m.hex}` }}>
                      <div className="flex w-16 shrink-0 flex-col items-center justify-center rounded-lg py-2" style={{ background: m.tint, color: m.hex }}>
                        <span className="text-[12px] font-semibold uppercase">{dt.toLocaleDateString('en-IN', { month: 'short' })}</span>
                        <span className="text-[24px] font-semibold leading-8 tabular-nums">{dt.getDate()}</span>
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2"><Avatar name={f.patient.name} size={26} /><b className="truncate">{f.patient.name}</b></div>
                        <div className="mt-1 text-[12.5px] text-text3">{f.department} · {f.condition}</div>
                        <div className="mt-2 flex flex-wrap items-center gap-1.5"><MetaChip m={m} />{f.source && <SourceChip>{f.source}</SourceChip>}</div>
                        <div className="mt-3 flex gap-2">
                          <Button size="sm" icon={f.status === 'missed' ? PhoneCall : CalendarClock} onClick={() => setBook(f)} style={{ background: m.hex }}>{m.action}</Button>
                          <Button size="sm" variant="ghost" onClick={() => nav(`/aftercare/patient/${f.enrolment_id}`)}>Record</Button>
                        </div>
                      </div>
                    </Card>
                  )
                })}
              </div>
            )}
          </>
        )
      }}</Async>
      {book && <BookModal f={book} onClose={() => setBook(null)} />}
    </div>
  )
}

function BookModal({ f, onClose }: { f: F; onClose: () => void }) {
  const qc = useQueryClient()
  const [date, setDate] = useState(() => new Date(Date.now() + 3 * 864e5).toISOString().slice(0, 10))
  const [now] = useState(Date.now)
  const quick = [2, 3, 5, 7].map((n) => new Date(now + n * 864e5).toISOString().slice(0, 10))
  const m = useMutation({ mutationFn: () => post(`/aftercare/follow-ups/${f.id}/book`, { due_on: date }), onSuccess: () => { qc.invalidateQueries({ queryKey: ['aftercare'] }); onClose() } })
  return (
    <Modal open onClose={onClose} title={`Book a visit for ${f.patient.name}`}
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button icon={CalendarCheck} loading={m.isPending} onClick={() => m.mutate()}>Confirm visit</Button></>}>
      <div className="mb-3 flex flex-wrap gap-2">
        {quick.map((d) => <Chip key={d} color="aftercare" active={d === date} onClick={() => setDate(d)}>{new Date(d).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })}</Chip>)}
      </div>
      <Field label="Date"><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
    </Modal>
  )
}
