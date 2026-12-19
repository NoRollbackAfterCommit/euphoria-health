import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, CircleHelp, FilePlus2, GitCompare, Pencil, PhoneCall, ScrollText, ShieldCheck, Siren, Sparkles, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApprovalBar, Async, Button, Card, Field, Input, Modal, PageTitle, StatusChip, Tabs, Textarea, clsx, type Status } from '../../../components/ui'
import { api, post } from '../../../lib/api'
import { IfCan, useAuth } from '../../../lib/auth'
import { fmtDate } from '../../../lib/format'
import { conditionIcon } from '../lib'

type ScriptRow = {
  id: string; name: string; condition: string; state: 'waiting' | 'draft' | 'signed'
  latest: { id: string; version_no: number; status: string; created_at: string } | null
  in_use: { version_no: number; signed_off_at: string; signed_by: string } | null
}
type Ans = { id: string; key: string; label_en: string; is_red_flag: boolean; then_action: string }
type Q = { id: string; position: number; key: string; text_en: string; text_bn: string | null; text_hi: string | null; answers: Ans[]; days: number[]; change?: string | null; change_note?: string }
type Detail = ScriptRow & {
  versions: { id: string; version_no: number; status: string; signed_by: string | null; signed_off_at: string | null }[]
  version: { id: string; version_no: number; status: string }; compare_with: { version_no: number } | null; questions: Q[]; rules: string[]
}
const STATE: Record<string, { label: string; status: Status }> = { waiting: { label: 'Waiting for you', status: 'watch' }, draft: { label: 'Draft', status: 'neutral' }, signed: { label: 'Signed off', status: 'good' } }

export function Scripts() {
  const nav = useNavigate()
  const [filter, setFilter] = useState<'all' | 'waiting' | 'draft' | 'signed'>('all')
  const [sel, setSel] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)
  const l = useQuery({ queryKey: ['aftercare', 'scripts', filter], queryFn: () => api<{ counts: Record<string, number>; items: ScriptRow[] }>(`/aftercare/scripts?filter=${filter}`) })
  const id = sel ?? l.data?.items[0]?.id
  return (
    <div className="space-y-5">
      <PageTitle title="Call scripts" subtitle="Fixed questions, fixed answers. Calls use only the signed-off version."
        actions={<Button icon={FilePlus2} onClick={() => setCreating(true)} className="!bg-[#EC4899]">New script</Button>} />
      <Async q={l}>{(d) => (
        <div className="grid gap-5 xl:grid-cols-[340px_minmax(0,1fr)]">
          <div className="space-y-3">
            <Tabs color="aftercare" value={filter} onChange={(v) => { setFilter(v); setSel(null) }} items={[
              { value: 'all', label: 'All', count: d.counts.all }, { value: 'waiting', label: 'For you', count: d.counts.waiting },
              { value: 'draft', label: 'Drafts', count: d.counts.draft }]} />
            {d.items.map((s) => {
              const Icon = conditionIcon(s.condition)
              return (
                <button key={s.id} type="button" onClick={() => setSel(s.id)}
                  className={clsx('flex w-full cursor-pointer items-center gap-3 rounded-2xl border bg-white p-3 text-left transition hover:shadow-sm', id === s.id ? 'border-[#EC4899] ring-2 ring-[#EC4899]/20' : 'border-line')}>
                  <span className="inline-flex size-10 shrink-0 items-center justify-center rounded-xl bg-[#FDE7F3] text-[#EC4899]"><Icon className="size-5" /></span>
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-semibold">{s.condition}</div>
                    <div className="text-[12.5px] text-text3">v{s.latest?.version_no}{s.in_use && s.in_use.version_no !== s.latest?.version_no ? ` · v${s.in_use.version_no} in use` : ''}</div>
                  </div>
                  <StatusChip status={STATE[s.state].status}>{STATE[s.state].label}</StatusChip>
                </button>
              )
            })}
          </div>
          {id && <ScriptDetail key={id} id={id} onEdit={(qid) => nav(`/aftercare/questions/${qid}`)} />}
        </div>
      )}</Async>
      {creating && <NewScript onClose={() => setCreating(false)} onDone={(sid) => { setCreating(false); setFilter('all'); setSel(sid) }} />}
    </div>
  )
}

function ScriptDetail({ id, onEdit }: { id: string; onEdit: (qid: string) => void }) {
  const qc = useQueryClient()
  const { me } = useAuth()
  const [ver, setVer] = useState<string | undefined>()
  const [day, setDay] = useState<'1' | '3' | '7'>('7')
  const [compare, setCompare] = useState(true)
  const [back, setBack] = useState(false)
  const [reason, setReason] = useState('')
  const s = useQuery({ queryKey: ['aftercare', 'script', id, ver], queryFn: () => api<Detail>(`/aftercare/scripts/${id}${ver ? `?version_id=${ver}` : ''}`) })
  const inv = () => qc.invalidateQueries({ queryKey: ['aftercare'] })
  const sign = useMutation({ mutationFn: (v: string) => post(`/aftercare/scripts/${id}/versions/${v}/sign-off`), onSuccess: inv })
  const sendBack = useMutation({ mutationFn: (v: string) => post(`/aftercare/scripts/${id}/versions/${v}/send-back`, { reason }), onSuccess: () => { setBack(false); inv() } })
  const newVer = useMutation({ mutationFn: () => post<{ id: string }>(`/aftercare/scripts/${id}/versions`), onSuccess: (r) => { setVer(r.id); inv() } })
  return (
    <Async q={s}>{(d) => {
      const qs = d.questions.filter((q) => q.days.includes(+day))
      const editable = d.version.status === 'draft' || d.version.status === 'in_review'
      return (
        <div className="space-y-4">
          <Card className="overflow-hidden">
            <div className="bg-gradient-to-r from-[#FDE7F3] to-white p-5">
              <div className="flex flex-wrap items-center gap-3">
                <ScrollText className="size-6 text-[#EC4899]" />
                <h2 className="text-[20px]">{d.condition}, version {d.version.version_no}</h2>
                <StatusChip status={d.version.status === 'approved' ? 'good' : d.version.status === 'in_review' ? 'watch' : 'neutral'}>
                  {{ approved: 'Signed off', in_review: 'Waiting for sign-off', draft: 'Draft', retired: 'Retired' }[d.version.status]}</StatusChip>
                <div className="ml-auto flex flex-wrap gap-2">
                  {d.versions.map((v) => (
                    <button key={v.id} type="button" onClick={() => setVer(v.id)}
                      className={clsx('h-8 cursor-pointer rounded-full px-3 text-[12.5px] font-bold', v.id === d.version.id ? 'bg-[#EC4899] text-white' : 'bg-white border border-line text-text2')}>v{v.version_no}</button>
                  ))}
                </div>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <Tabs color="aftercare" value={day} onChange={setDay} items={[{ value: '1', label: 'Day 1' }, { value: '3', label: 'Day 3' }, { value: '7', label: 'Day 7' }]} />
                {d.compare_with && <Button size="sm" variant={compare ? 'primary' : 'secondary'} icon={GitCompare} onClick={() => setCompare(!compare)}>Compare with v{d.compare_with.version_no}</Button>}
                {!editable && <Button size="sm" variant="secondary" icon={Pencil} loading={newVer.isPending} onClick={() => newVer.mutate()}>Start new version</Button>}
              </div>
            </div>
            <div className="divide-y divide-line">
              {qs.map((q) => (
                <div key={q.id} className={clsx('flex gap-4 p-4', compare && q.change === 'new' && 'bg-[#ECFDF5]', compare && q.change === 'changed' && 'bg-[#FFFBEB]')}>
                  <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#EC4899] to-[#8B5CF6] font-bold text-white">{q.position}</span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">{q.text_en}</span>
                      {compare && q.change === 'new' && <StatusChip status="good" icon={Sparkles}>New</StatusChip>}
                      {compare && q.change === 'changed' && <StatusChip status="watch">Changed · {q.change_note}</StatusChip>}
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {q.answers.map((a) => (
                        <span key={a.id} className={clsx('inline-flex h-7 items-center gap-1 rounded-full px-2.5 text-[12.5px] font-bold',
                          a.is_red_flag ? 'bg-[#F43F5E] text-white' : a.then_action === 'raise_task' ? 'bg-[#E0F4FE] text-[#0369a1]' : 'bg-mist text-text2')}>
                          {a.is_red_flag ? <Siren className="size-3.5" /> : a.then_action === 'raise_task' ? <PhoneCall className="size-3.5" /> : <ArrowRight className="size-3.5" />}
                          {a.label_en}
                        </span>
                      ))}
                    </div>
                  </div>
                  <Button size="sm" variant="ghost" icon={Pencil} onClick={() => onEdit(q.id)} disabled={!editable}>Edit</Button>
                </div>
              ))}
            </div>
          </Card>
          <div className="grid gap-3 md:grid-cols-3">
            {d.rules.map((r, i) => {
              const Icon = [ShieldCheck, CircleHelp, Siren][i] ?? ShieldCheck
              const hex = ['#22C55E', '#F59E0B', '#F43F5E'][i] ?? '#22C55E'
              return <Card key={r} className="flex gap-3 p-3.5 text-[13px]"><span className="inline-flex size-8 shrink-0 items-center justify-center rounded-lg text-white" style={{ background: hex }}><Icon className="size-4" /></span>{r}</Card>
            })}
          </div>
          {d.version.status === 'in_review' && me && (
            <IfCan module="aftercare" waitingFor="the nursing head">
              <ApprovalBar who={me.full_name} role="Nursing head" primary={`Sign off version ${d.version.version_no}`}
                loading={sign.isPending} onPrimary={() => sign.mutate(d.version.id)} onSendBack={() => setBack(true)} />
            </IfCan>
          )}
          {d.version.status === 'approved' && d.versions.find((v) => v.id === d.version.id)?.signed_by && (
            <ApprovalBar who="" role="" primary="" onPrimary={() => {}} done={{ by: d.versions.find((v) => v.id === d.version.id)!.signed_by!, at: fmtDate(d.versions.find((v) => v.id === d.version.id)!.signed_off_at) }} />
          )}
          {(sign.error || sendBack.error) && <div className="text-[13px] text-critical">{((sign.error || sendBack.error) as Error).message}</div>}
          <Modal open={back} onClose={() => setBack(false)} title="Send back for changes"
            footer={<><Button variant="secondary" onClick={() => setBack(false)}>Cancel</Button><Button icon={Undo2} loading={sendBack.isPending} onClick={() => sendBack.mutate(d.version.id)}>Send back</Button></>}>
            <Textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="What needs changing" />
          </Modal>
        </div>
      )
    }}</Async>
  )
}

function NewScript({ onClose, onDone }: { onClose: () => void; onDone: (id: string) => void }) {
  const qc = useQueryClient()
  const [name, setName] = useState('')
  const m = useMutation({ mutationFn: () => post<{ id: string }>('/aftercare/scripts', { name }), onSuccess: (r) => { qc.invalidateQueries({ queryKey: ['aftercare'] }); onDone(r.id) } })
  return (
    <Modal open onClose={onClose} title="New script"
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button disabled={!name} loading={m.isPending} onClick={() => m.mutate()}>Create draft</Button></>}>
      <Field label="Condition" error={m.error ? (m.error as Error).message : undefined}><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Hernia repair" /></Field>
    </Modal>
  )
}
