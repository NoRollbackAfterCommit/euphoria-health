import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookCheck, Building2, CheckCircle2, ChevronRight, FilePen, FilePlus2, Hourglass, Landmark, ListChecks, Pencil, Send, ShieldCheck, Trash2, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApprovalBar, Async, Avatar, BackLink, Button, Card, Chip, Field, Input, Modal, ModuleHero, Select, Toggle, clsx } from '../../../components/ui'
import { api, del, post, put } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { ago, fmtDate } from '../../../lib/format'
import { Flash, WhoChip } from '../lib'

type Pack = { id: string; name: string; scheme: string; payer_kind: string; documents: number; version: number; state: 'in_use' | 'draft' | 'waiting'; changed_by: string | null; changed_at: string }
type Item = { label: string; who: string; when: string; doc_type: string; stage?: string; mandatory?: boolean; if_missing?: string; ask_at?: string; trigger?: string; readable?: string; why?: string
  changed: Record<string, unknown>; new: boolean }
type Detail = { id: string; name: string; key: string; state: Pack['state']; version: number; in_use_version: number | null; items: Item[]; change_note: string | null
  catalogue: { doc_type: string; label: string; who: string; when: string }[]; other_packs: { id: string; name: string; scheme: string | null }[]
  changed_by: string | null; changed_at: string; versions: { version: number; approved_by: string | null; approved_at: string | null; changed_by: string | null; at: string; note: string | null }[] }

const STATE = {
  in_use: { label: 'In use', color: '#22C55E', icon: CheckCircle2 },
  draft: { label: 'Draft', color: '#F59E0B', icon: FilePen },
  waiting: { label: 'Waiting for approval', color: '#8B5CF6', icon: Hourglass },
}
const WHO = ['Insurance desk', 'Ward nurse', 'Treating doctor', 'Surgeon', 'Anaesthetist', 'Radiology', 'Laboratory', 'Billing']
const KEEP = ['doc_type', 'label', 'stage', 'mandatory', 'if_missing', 'who', 'when', 'ask_at', 'trigger', 'readable', 'why'] as const
type NewDoc = { label: string; doc_type?: string; stage: 'preauth' | 'claim'; mandatory: boolean; who: string; ask_at: string; if_missing: string
  trigger: string; readable: string; why: string; also_pack_ids: string[] }
const BLANK: NewDoc = { label: '', stage: 'claim', mandatory: true, who: 'Insurance desk', ask_at: 'Before discharge', if_missing: 'not_ready', trigger: '', readable: '', why: '', also_pack_ids: [] }
const clean = (it: Item) => Object.fromEntries(KEEP.filter((k) => it[k] !== undefined && it[k] !== null).map((k) => [k, it[k]]))

export function RulesList() {
  const nav = useNavigate()
  const [f, setF] = useState<'all' | 'government' | 'private' | 'draft'>('all')
  const q = useQuery({ queryKey: ['claims', 'rules', f], queryFn: () => api<Pack[]>(`/claims/rules/list${f === 'all' ? '' : `?scheme=${f}`}`) })
  return (
    <div className="space-y-5">
      <ModuleHero module="claims" icon={ListChecks} title="Checklist rules" subtitle="What each payer needs, per package — changed only with approval"
        stats={q.data && f === 'all' ? [{ label: 'packages', value: q.data.length, icon: BookCheck }, { label: 'drafts', value: q.data.filter((x) => x.state === 'draft').length, icon: FilePen },
          { label: 'waiting', value: q.data.filter((x) => x.state === 'waiting').length, icon: Hourglass }] : undefined} />
      <div className="flex flex-wrap gap-2">
        <Chip color="claims" active={f === 'all'} onClick={() => setF('all')}>All</Chip>
        <Chip color="eldercare" icon={Landmark} active={f === 'government'} onClick={() => setF('government')}>Government</Chip>
        <Chip color="aftercare" icon={Building2} active={f === 'private'} onClick={() => setF('private')}>Private</Chip>
        <Chip color="claims" icon={FilePen} active={f === 'draft'} onClick={() => setF('draft')}>Changes in progress</Chip>
      </div>
      <Async q={q}>{(rows) => (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {rows.map((p) => {
            const S = STATE[p.state]
            const gov = p.payer_kind === 'government'
            return (
              <button key={p.id} onClick={() => nav(`/claims/rules/${p.id}`)} className="group relative overflow-hidden rounded-2xl border border-line bg-white p-4 text-left transition hover:-translate-y-0.5 hover:shadow-md">
                <div className="absolute inset-x-0 top-0 h-1.5" style={{ background: S.color }} />
                <div className="flex items-start gap-3">
                  <span className={clsx('inline-flex size-11 items-center justify-center rounded-2xl text-white bg-gradient-to-br', gov ? 'from-[#0ea5e9] to-[#2545F5]' : 'from-[#ec4899] to-[#f97316]')}>
                    {gov ? <Landmark className="size-5" /> : <Building2 className="size-5" />}</span>
                  <div className="min-w-0 flex-1"><div className="font-semibold leading-5">{p.name}</div><div className="text-[12.5px] text-text2">{p.scheme}</div></div>
                  <ChevronRight className="size-5 text-text3 group-hover:translate-x-0.5" />
                </div>
                <div className="mt-3 flex items-center gap-2">
                  <span className="rounded-full bg-[#FEF3C7] px-2.5 py-0.5 text-[12px] font-bold text-[#b45309]">{p.documents} docs</span>
                  <span className="rounded-full bg-mist px-2.5 py-0.5 text-[12px] font-bold">v{p.version}</span>
                  <span className="ml-auto inline-flex items-center gap-1 text-[12px] font-bold" style={{ color: S.color }}><S.icon className="size-3.5" />{S.label}</span>
                </div>
                <div className="mt-2 text-[12px] text-text3">{p.changed_by} · {ago(p.changed_at)}</div>
              </button>
            )
          })}
        </div>
      )}</Async>
    </div>
  )
}

export function RuleDetail() {
  const { pid = '' } = useParams()
  const qc = useQueryClient()
  const { me, hasRole } = useAuth()
  const [edit, setEdit] = useState<{ i: number; it: Item } | null>(null)
  const [msg, setMsg] = useState<{ m: string; bad?: boolean } | null>(null)
  const [add, setAdd] = useState<NewDoc | null>(null)
  const q = useQuery({ queryKey: ['claims', 'rule', pid], queryFn: () => api<Detail>(`/claims/rules/${pid}`) })
  const ok = (m: string) => { setMsg({ m }); qc.invalidateQueries({ queryKey: ['claims'] }) }
  const fail = (e: Error) => setMsg({ m: e.message, bad: true })
  const save = useMutation({ mutationFn: (items: Item[]) => put<Detail>(`/claims/rules/${pid}/draft`, { items: items.map(clean) }),
    onSuccess: (d) => { qc.setQueryData(['claims', 'rule', pid], d); setEdit(null); ok('Draft saved') }, onError: fail })
  const addDoc = useMutation({ mutationFn: (b: NewDoc) => post<Detail & { added_to: { name: string }[]; skipped: { name: string; reason: string }[] }>(`/claims/rules/${pid}/documents`, b),
    onSuccess: (d, b) => {
      qc.setQueryData(['claims', 'rule', pid], d); setAdd(null)
      const more = d.added_to.length - 1
      ok(`${b.label} added to the draft${more > 0 ? ` and ${more} other package${more === 1 ? '' : 's'}` : ''}${d.skipped.length ? ` · skipped ${d.skipped.map((x) => `${x.name} (${x.reason})`).join(', ')}` : ''}`)
    }, onError: fail })
  const submit = useMutation({ mutationFn: () => post(`/claims/rules/${pid}/submit`), onSuccess: () => ok('Sent to the billing manager'), onError: fail })
  const approve = useMutation({ mutationFn: () => post(`/claims/rules/${pid}/approve`), onSuccess: () => ok('Approved. New claims use this version.'), onError: fail })
  const discard = useMutation({ mutationFn: () => del(`/claims/rules/${pid}/draft`), onSuccess: () => ok('Draft discarded'), onError: fail })

  return (
    <div className="space-y-5">
      <BackLink to="/claims/rules" label="checklist rules" />
      <Async q={q}>{(d) => {
        const S = STATE[d.state]
        const diff = d.items.filter((i) => i.new || Object.keys(i.changed).length).length
        return (
          <>
            <Card className="overflow-hidden">
              <div className="flex flex-wrap items-center gap-4 bg-gradient-to-r from-[#fffbeb] to-white p-5">
                <span className="inline-flex size-12 items-center justify-center rounded-2xl text-white" style={{ background: S.color }}><S.icon className="size-6" /></span>
                <div className="flex-1"><h1 className="text-[24px] leading-8">{d.name}</h1><div className="text-[13px] text-text2">{d.key} · {d.items.length} documents</div></div>
                <div className="flex items-center gap-2">
                  {d.in_use_version && <VerPill v={d.in_use_version} label="in use" c="#22C55E" />}
                  {d.state !== 'in_use' && <><ChevronRight className="size-4 text-text3" /><VerPill v={d.version} label={S.label.toLowerCase()} c={S.color} /></>}
                </div>
              </div>
              {d.state !== 'in_use' && (
                <div className="flex flex-wrap items-center gap-3 border-t border-line px-5 py-3 text-[13.5px]">
                  <Avatar name={d.changed_by ?? '?'} size={28} /><span><b>{d.changed_by}</b> · {ago(d.changed_at)}</span>
                  {d.change_note && <span className="rounded-lg bg-[#FFFBEB] px-2.5 py-1 text-[#92400e]">“{d.change_note}”</span>}
                  <span className="ml-auto rounded-full bg-[#FEF3C7] px-2.5 py-1 text-[12px] font-bold text-[#b45309]">{diff} change{diff === 1 ? '' : 's'}</span>
                </div>
              )}
            </Card>
            {msg && <Flash msg={msg.m} tone={msg.bad ? 'bad' : 'good'} />}

            <div className="grid gap-4 lg:grid-cols-[1fr_280px]">
              <Card className="overflow-hidden">
                <div className="grid grid-cols-[1fr_140px_150px_110px_70px] gap-3 border-b border-line bg-mist px-5 py-2.5 text-[12px] font-semibold uppercase tracking-wide text-text3">
                  <span>Document</span><span>Who</span><span>When</span><span>If missing</span><span />
                </div>
                <div className="divide-y divide-line">
                  {d.items.map((it, i) => {
                    const ch = Object.keys(it.changed)
                    const hl = (k: string) => ch.includes(k) && 'rounded-md bg-[#FEF3C7] px-1.5 ring-1 ring-[#F59E0B]'
                    return (
                      <div key={it.doc_type} className={clsx('grid grid-cols-[1fr_140px_150px_110px_70px] items-center gap-3 px-5 py-3', it.new ? 'bg-good-bg/60' : ch.length ? 'bg-[#FFFBEB]/70' : '')}>
                        <div>
                          <div className="flex items-center gap-2 font-semibold">{it.label}{it.new && <span className="rounded-full bg-good px-2 py-0.5 text-[10.5px] font-bold uppercase text-white">New</span>}
                            {!it.mandatory && it.mandatory !== undefined && <span className="rounded-full bg-mist px-2 py-0.5 text-[10.5px] font-bold uppercase text-text2">Optional</span>}</div>
                          {(it.readable || it.trigger) && <div className={clsx('mt-0.5 w-fit text-[12.5px] text-text2', hl('readable') || hl('trigger'))}>{it.trigger ? `Only if: ${it.trigger.toLowerCase()}` : it.readable}</div>}
                          {ch.map((k) => <div key={k} className="mt-0.5 text-[11.5px] text-text3">was: <s>{String(it.changed[k] ?? 'not set')}</s></div>)}
                        </div>
                        <div className={clsx('w-fit', hl('who'))}><WhoChip who={it.who} /></div>
                        <div className={clsx('w-fit text-[13px]', hl('ask_at') || hl('when'))}>{it.ask_at ?? it.when}</div>
                        <div className={clsx('w-fit', hl('if_missing'))}><span className={clsx('rounded-full px-2 py-0.5 text-[11.5px] font-bold', it.if_missing === 'needs_fixes' ? 'bg-[#FEF3C7] text-[#b45309]' : 'bg-critical-bg text-critical')}>
                          {it.if_missing === 'needs_fixes' ? 'Needs fix' : 'Not ready'}</span></div>
                        <div className="flex justify-end gap-1">
                          {d.state !== 'waiting' && <>
                            <button aria-label="Change" className="inline-flex size-8 items-center justify-center rounded-lg text-text2 hover:bg-mist" onClick={() => setEdit({ i, it: { ...it } })}><Pencil className="size-4" /></button>
                            <button aria-label="Remove" className="inline-flex size-8 items-center justify-center rounded-lg text-critical hover:bg-critical-bg" onClick={() => save.mutate(d.items.filter((_, j) => j !== i))}><Trash2 className="size-4" /></button></>}
                        </div>
                      </div>
                    )
                  })}
                </div>
                {d.state !== 'waiting' && (
                  <div className="border-t border-line px-5 py-3">
                    <Button variant="secondary" size="sm" icon={FilePlus2} onClick={() => setAdd({ ...BLANK })}>Add a document</Button>
                  </div>
                )}
              </Card>
              <Card className="h-fit p-5">
                <div className="mb-3 font-heading text-[17px]">Versions</div>
                <ol className="relative space-y-4 border-l-2 border-line pl-5">
                  {d.versions.map((v) => (
                    <li key={v.version} className="relative">
                      <span className="absolute -left-[29px] top-0.5 inline-flex size-4 rounded-full ring-4 ring-white" style={{ background: v.approved_at ? '#22C55E' : '#F59E0B' }} />
                      <div className="flex items-center gap-2"><b>v{v.version}</b>{v.version === d.in_use_version && <span className="rounded-full bg-good-bg px-2 py-0.5 text-[11px] font-bold text-[#0c7a4d]">In use</span>}</div>
                      <div className="text-[12.5px] text-text2">{v.note}</div>
                      <div className="text-[11.5px] text-text3">{v.approved_by ? `Approved by ${v.approved_by} · ${fmtDate(v.approved_at)}` : `${v.changed_by} · not approved`}</div>
                    </li>
                  ))}
                </ol>
              </Card>
            </div>

            {d.state === 'draft' && (
              <Card className="sticky bottom-4 flex flex-wrap items-center gap-3 px-5 py-3.5 shadow-[0_12px_32px_-12px_rgba(14,22,51,.35)]">
                <FilePen className="size-5 text-[#F59E0B]" /><span className="flex-1 text-[14px]">Draft v{d.version}. New claims keep using v{d.in_use_version ?? '—'} until it is approved.</span>
                <Button variant="secondary" icon={Undo2} loading={discard.isPending} onClick={() => discard.mutate()}>Discard draft</Button>
                <Button icon={Send} loading={submit.isPending} onClick={() => submit.mutate()}>Send for approval</Button>
              </Card>
            )}
            {d.state === 'waiting' && (hasRole('billing_manager')
              ? <ApprovalBar who={me?.full_name ?? ''} role="Billing manager" primary={`Approve v${d.version}`} primaryIcon={ShieldCheck} onPrimary={() => approve.mutate()} loading={approve.isPending} onSendBack={() => discard.mutate()} />
              : <Card className="flex items-center gap-3 p-4"><Hourglass className="size-5 text-[#8B5CF6]" /><span className="text-[14px]">Waiting for the <b>billing manager</b> to approve v{d.version}.</span></Card>)}
          </>
        )
      }}</Async>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.it.label ?? ''}
        footer={<><Button variant="secondary" onClick={() => setEdit(null)}>Cancel</Button>
          <Button loading={save.isPending} onClick={() => { const items = [...q.data!.items]; items[edit!.i] = edit!.it; save.mutate(items) }}>Save to draft</Button></>}>
        {edit && (
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Who provides it"><Select value={edit.it.who} onChange={(e) => setEdit({ ...edit, it: { ...edit.it, who: e.target.value } })}>{WHO.map((w) => <option key={w}>{w}</option>)}</Select></Field>
            <Field label="Ask for it"><Input value={edit.it.ask_at ?? edit.it.when} onChange={(e) => setEdit({ ...edit, it: { ...edit.it, ask_at: e.target.value } })} /></Field>
            <Field label="If missing"><Select value={edit.it.if_missing ?? 'not_ready'} onChange={(e) => setEdit({ ...edit, it: { ...edit.it, if_missing: e.target.value } })}>
              <option value="not_ready">Not ready</option><option value="needs_fixes">Needs fix</option></Select></Field>
            <Field label="Must be readable"><Input value={edit.it.readable ?? ''} placeholder="e.g. signature page" onChange={(e) => setEdit({ ...edit, it: { ...edit.it, readable: e.target.value || undefined } })} /></Field>
            <div className="sm:col-span-2"><Toggle checked={edit.it.mandatory !== false} onChange={(v) => setEdit({ ...edit, it: { ...edit.it, mandatory: v } })} label="Always needed" /></div>
          </div>
        )}
      </Modal>
      {q.data && <AddDocument d={q.data} doc={add} setDoc={setAdd} saving={addDoc.isPending} onSave={(b) => addDoc.mutate(b)} />}
    </div>
  )
}

function VerPill({ v, label, c }: { v: number; label: string; c: string }) {
  return <div className="rounded-xl px-3 py-1.5 text-center" style={{ background: `${c}1A` }}><div className="font-heading text-[18px] leading-5" style={{ color: c }}>v{v}</div><div className="text-[11px] text-text2">{label}</div></div>
}

function AddDocument({ d, doc, setDoc, saving, onSave }: { d: Detail; doc: NewDoc | null; setDoc: (x: NewDoc | null) => void; saving: boolean; onSave: (b: NewDoc) => void }) {
  const set = (p: Partial<NewDoc>) => doc && setDoc({ ...doc, ...p })
  const pick = (label: string) => {
    const c = d.catalogue.find((x) => x.label === label)
    set(c ? { label, doc_type: c.doc_type, who: c.who, ask_at: c.when } : { label, doc_type: undefined })
  }
  const toggle = (id: string) => doc && set({ also_pack_ids: doc.also_pack_ids.includes(id) ? doc.also_pack_ids.filter((x) => x !== id) : [...doc.also_pack_ids, id] })
  const dup = !!doc && d.items.some((i) => i.label.toLowerCase() === doc.label.trim().toLowerCase())
  return (
    <Modal open={!!doc} onClose={() => setDoc(null)} title="Add a document" wide
      footer={<><Button variant="secondary" onClick={() => setDoc(null)}>Cancel</Button>
        <Button icon={FilePlus2} loading={saving} disabled={!doc?.label.trim() || dup} onClick={() => doc && onSave(doc)}>Add to draft</Button></>}>
      {doc && (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Field label="Document" error={dup ? 'Already on this checklist' : undefined} help="Pick from the list or type a new name">
              <Input list="claims-doc-catalogue" value={doc.label} autoFocus placeholder="e.g. Referral letter" onChange={(e) => pick(e.target.value)} />
              <datalist id="claims-doc-catalogue">{d.catalogue.map((c) => <option key={c.doc_type} value={c.label} />)}</datalist>
            </Field>
          </div>
          <Field label="Needed for"><Select value={doc.stage} onChange={(e) => set({ stage: e.target.value as NewDoc['stage'] })}>
            <option value="preauth">Pre-authorisation</option><option value="claim">Final claim</option></Select></Field>
          <Field label="Who provides it"><Select value={doc.who} onChange={(e) => set({ who: e.target.value })}>
            {[...new Set([...WHO, doc.who])].map((w) => <option key={w}>{w}</option>)}</Select></Field>
          <Field label="Ask for it"><Input value={doc.ask_at} onChange={(e) => set({ ask_at: e.target.value })} /></Field>
          <Field label="If missing"><Select value={doc.if_missing} onChange={(e) => set({ if_missing: e.target.value })}>
            <option value="not_ready">Not ready</option><option value="needs_fixes">Needs fix</option></Select></Field>
          <Field label="Only if" help="Leave empty if always asked"><Input value={doc.trigger} placeholder="e.g. The bill has an implant line" onChange={(e) => set({ trigger: e.target.value })} /></Field>
          <Field label="Must be readable"><Input value={doc.readable} placeholder="e.g. signature page" onChange={(e) => set({ readable: e.target.value })} /></Field>
          <div className="sm:col-span-2"><Field label="Why"><Input value={doc.why} placeholder="Shown to staff as the reason" onChange={(e) => set({ why: e.target.value })} /></Field></div>
          <div className="sm:col-span-2"><Toggle checked={doc.mandatory} onChange={(v) => set({ mandatory: v })} label={doc.mandatory ? 'Required' : 'Optional'} /></div>
          <div className="sm:col-span-2">
            <div className="mb-1.5 text-[14px] font-medium">Applies to</div>
            <div className="flex flex-wrap gap-2">
              <span className="rounded-full bg-[#FEF3C7] px-2.5 py-1 text-[12.5px] font-bold text-[#b45309]">{d.name} · this package</span>
              {d.other_packs.map((p) => {
                const on = doc.also_pack_ids.includes(p.id)
                return <button key={p.id} type="button" aria-pressed={on} onClick={() => toggle(p.id)}
                  className={clsx('rounded-full border px-2.5 py-1 text-[12.5px] font-semibold transition', on ? 'border-[#F59E0B] bg-[#FFFBEB] text-[#92400e]' : 'border-line text-text2 hover:bg-mist')}>
                  {on && <CheckCircle2 className="-mt-0.5 mr-1 inline size-3.5" />}{p.name}{p.scheme && <span className="text-text3"> · {p.scheme}</span>}</button>
              })}
            </div>
            <div className="mt-1 text-[12.5px] text-text3">Each package gets it in its own draft, approved separately.</div>
          </div>
        </div>
      )}
    </Modal>
  )
}
