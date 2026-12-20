import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, Lock, Moon, Phone, Save, UserPlus, Users } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Async, Avatar, Button, Card, Field, Input, Modal, Panel, StatusChip, clsx } from '../../../components/ui'
import { useResetOn } from '../../../lib/hooks'
import { api, post, put } from '../../../lib/api'
import { HomeHeader, Notice, reachIcon } from '../lib'
import type { Contacts as ContactsData } from '../types'

export function Contacts() {
  const { hid } = useParams()
  const qc = useQueryClient()
  const key = ['eldercare', 'contacts', hid]
  const q = useQuery({ queryKey: key, queryFn: () => api<ContactsData>(`/eldercare/homes/${hid}/contacts`) })
  const [order, setOrder] = useState<ContactsData['items']>([])
  const [adding, setAdding] = useState(false)
  const [form, setForm] = useState({ full_name: '', relation: '', phone: '', from: '08:00', to: '22:00' })
  useResetOn([q.data], () => { if (q.data) setOrder(q.data.items) })
  const save = useMutation({ mutationFn: () => put<ContactsData>(`/eldercare/homes/${hid}/contacts/order`, { contact_ids: order.map((c) => c.id) }), onSuccess: (d) => qc.setQueryData(key, d) })
  const add = useMutation({
    mutationFn: () => post<ContactsData>(`/eldercare/homes/${hid}/contacts`, { full_name: form.full_name, relation: form.relation || null, phone: form.phone || null, reach_by: ['call', 'sms'], available_hours: { from: form.from, to: form.to } }),
    onSuccess: (d) => { qc.setQueryData(key, d); setAdding(false); setForm({ full_name: '', relation: '', phone: '', from: '08:00', to: '22:00' }) },
  })
  const move = (i: number, dir: -1 | 1) => setOrder((o) => { const n = [...o]; [n[i], n[i + dir]] = [n[i + dir], n[i]]; return n })
  return (
    <div className="space-y-5">
      <Async q={q}>{(d) => {
        const changed = order.map((c) => c.id).join() !== d.items.map((c) => c.id).join()
        const movable = order.filter((c) => !c.is_care_desk).length
        return (
          <>
            <HomeHeader home={d.home} />
            {d.night_gap && (
              <Card className="flex items-center gap-3 border-[#D48806]/40 bg-watch-bg px-5 py-3.5">
                <span className="inline-flex size-10 items-center justify-center rounded-lg bg-watch-bg text-watch"><Moon className="size-[18px]" /></span>
                <div className="flex-1 text-[14px]"><b>Night gap {d.night_gap_hours}.</b> <span className="text-text2">Only the care desk answers then. Add someone who can take night calls.</span></div>
              </Card>
            )}
            <Panel title="Who we call, in order" icon={Users} color="eldercare"
              action={<div className="flex gap-2"><Button size="sm" variant="secondary" icon={UserPlus} onClick={() => setAdding(true)}>Add person</Button><Button size="sm" icon={Save} disabled={!changed} loading={save.isPending} onClick={() => save.mutate()}>Save order</Button></div>}>
              <ol className="space-y-2.5">
                {order.map((c, i) => (
                  <li key={c.id} className={clsx('flex flex-wrap items-center gap-3 rounded-lg border-2 p-3', c.is_care_desk ? 'border-dashed border-line bg-mist' : 'border-line bg-white')}>
                    <span className="inline-flex size-8 shrink-0 items-center justify-center rounded-full text-[14px] font-semibold text-white" style={{ background: c.is_care_desk ? '#64748B' : '#3A7CC0' }}>{i + 1}</span>
                    <Avatar name={c.full_name} size={40} />
                    <div className="min-w-[180px] flex-1">
                      <div className="font-semibold">{c.full_name} <span className="font-normal text-text3">· {c.relation}</span></div>
                      <div className="flex items-center gap-1 text-[13px] text-text2"><Phone className="size-3.5" />{c.phone ?? '[PHONE]'}</div>
                    </div>
                    <div className="flex items-center gap-1">
                      {(c.reach_by ?? []).map((r: string) => { const I = reachIcon[r] ?? Phone; return <span key={r} title={r} className="inline-flex size-8 items-center justify-center rounded-lg bg-[#EEF4FA] text-[#285E96]"><I className="size-4" /></span> })}
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-md bg-mist px-2 py-1 text-[12.5px] font-medium text-text2">{c.available_hours?.from ?? '00:00'}–{c.available_hours?.to ?? '23:59'}</span>
                    {c.is_care_desk ? <StatusChip status="neutral" icon={Lock}>Always last</StatusChip> : (
                      <div className="flex gap-1">
                        <Button size="sm" variant="ghost" icon={ArrowUp} aria-label="Move up" disabled={i === 0} onClick={() => move(i, -1)} />
                        <Button size="sm" variant="ghost" icon={ArrowDown} aria-label="Move down" disabled={i >= movable - 1} onClick={() => move(i, 1)} />
                      </div>
                    )}
                  </li>
                ))}
              </ol>
              <p className="mt-3 text-[13px] text-text3">{d.sms_fallback}</p>
            </Panel>
            <Notice text={d.notice} />
            <Modal open={adding} onClose={() => setAdding(false)} title="Add a person to call"
              footer={<><Button variant="secondary" onClick={() => setAdding(false)}>Cancel</Button><Button disabled={!form.full_name} loading={add.isPending} onClick={() => add.mutate()}>Add</Button></>}>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Name"><Input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></Field>
                <Field label="Relation"><Input value={form.relation} placeholder="Neighbour" onChange={(e) => setForm({ ...form, relation: e.target.value })} /></Field>
                <Field label="Phone"><Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
                <div className="grid grid-cols-2 gap-2">
                  <Field label="From"><Input type="time" value={form.from} onChange={(e) => setForm({ ...form, from: e.target.value })} /></Field>
                  <Field label="To"><Input type="time" value={form.to} onChange={(e) => setForm({ ...form, to: e.target.value })} /></Field>
                </div>
              </div>
            </Modal>
          </>
        )
      }}</Async>
    </div>
  )
}
