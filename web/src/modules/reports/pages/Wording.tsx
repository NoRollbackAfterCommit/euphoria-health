import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, CircleCheck, Pencil, Play, Save, Send, ShieldCheck, Sparkles, Trash2, XCircle } from 'lucide-react'
import { Fragment, useState } from 'react'
import { useParams } from 'react-router-dom'
import { ApprovalBar, Async, Button, Card, EmptyState, IconButton, Input, PageTitle, StatusChip, Tabs, Textarea, clsx } from '../../../components/ui'
import { useResetOn } from '../../../lib/hooks'
import { api, del, post, put } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { fmtDate } from '../../../lib/format'
import { LANG_LABEL } from '../../../lib/format'

type Body = { result: string; what?: string; questions?: string[]; new_questions?: string[]; version?: number }
type W = {
  test: { id: string; code: string; name: string; unit: string }; case: string; cases: { key: string; label: string }[]
  languages: Record<string, Body>; versions: { version: number; state: string; approved_by: string | null; at: string; languages: string[] }[]
  has_draft: boolean; status: string; checks: { label: string; passed: boolean }[]
}
const LANG_COLOR: Record<string, string> = { en: '#2545F5', bn: '#8B5CF6', hi: '#EC4899' }

export function Wording() {
  const { id = '' } = useParams()
  const [c, setC] = useState('below')
  const q = useQuery({ queryKey: ['reports', 'wording', id, c], queryFn: () => api<W>(`/reports/catalogue/tests/${id}/wording?case=${c}`) })
  return (
    <div className="space-y-5 pb-4">
      <Async q={q}>{(w) => <Editor w={w} c={c} setC={setC} />}</Async>
    </div>
  )
}

function Editor({ w, c, setC }: { w: W; c: string; setC: (v: string) => void }) {
  const { me, hasRole } = useAuth()
  const qc = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [texts, setTexts] = useState<Record<string, Body>>(w.languages)
  useResetOn([w], () => { setTexts(w.languages); setEditing(false) })
  const refresh = () => qc.invalidateQueries({ queryKey: ['reports'] })
  const save = useMutation({ mutationFn: () => put(`/reports/catalogue/tests/${w.test.id}/wording`, { case: c, texts: Object.fromEntries(Object.entries(texts).map(([k, v]) => [k, { result: v.result, what: v.what, questions: v.questions }])) }), onSuccess: () => { setEditing(false); refresh() } })
  const submit = useMutation({ mutationFn: () => post(`/reports/catalogue/tests/${w.test.id}/wording/submit`, { case: c }), onSuccess: refresh })
  const approve = useMutation({ mutationFn: () => post(`/reports/catalogue/tests/${w.test.id}/wording/approve`, { case: c }), onSuccess: refresh })
  const discard = useMutation({ mutationFn: () => del(`/reports/catalogue/tests/${w.test.id}/wording/draft?case=${c}`), onSuccess: refresh })
  const langs = ['en', 'bn', 'hi']
  const draft = w.versions.find((v) => v.state === 'draft')
  const inUse = w.versions.find((v) => v.state === 'in_use')

  return (
    <>
      <PageTitle back={{ to: '/reports/tests', label: 'test catalogue' }} title={`${w.test.name}: wording for patients`}
        subtitle={inUse ? `Version ${inUse.version} is in use${draft ? ` · draft version ${draft.version}` : ''}` : 'No approved version yet'}
        actions={<>{!editing && <Button variant="secondary" icon={Pencil} onClick={() => { setEditing(true); if (!Object.keys(texts).length) setTexts({ en: { result: '', questions: [] }, bn: { result: '', questions: [] }, hi: { result: '', questions: [] } }) }}>Edit</Button>}</>} />
      <Tabs color="reports" value={c} onChange={setC} items={w.cases.map((x) => ({ value: x.key, label: x.label }))} />

      {!Object.keys(texts).length && !editing ? <Card><EmptyState icon={Sparkles} color="reports" title="No wording for this case" hint="Patients get the general wording until this is approved." action={<Button icon={Pencil} onClick={() => { setEditing(true); setTexts({ en: { result: '', questions: [] }, bn: { result: '', questions: [] }, hi: { result: '', questions: [] } }) }}>Write wording</Button>} /></Card> : (
        <div className="grid gap-4 xl:grid-cols-3">
          {langs.map((l) => {
            const b = texts[l]
            return (
              <Card key={l} className="overflow-hidden">
                <div className="flex items-center gap-2 px-4 py-2.5 text-white" style={{ background: LANG_COLOR[l] }}>
                  <b className="flex-1 text-[15px]">{LANG_LABEL[l]}</b>
                  {b ? <IconButton icon={Play} label="Listen" className="text-white hover:bg-white/20 hover:text-white" /> : <StatusChip status="critical" icon={XCircle}>Missing</StatusChip>}
                </div>
                {b ? (
                  <div className="space-y-3 p-4">
                    <Section label="Result sentence">
                      {editing ? <Textarea value={b.result} onChange={(e) => setTexts({ ...texts, [l]: { ...b, result: e.target.value } })} /> : <Filled text={b.result} />}
                    </Section>
                    <Section label="What this test is">
                      {editing ? <Input value={b.what ?? ''} onChange={(e) => setTexts({ ...texts, [l]: { ...b, what: e.target.value } })} /> : <p className="text-[14px]">{b.what || '—'}</p>}
                    </Section>
                    <Section label="Questions for the doctor">
                      <div className="space-y-1.5">
                        {(b.questions ?? []).map((qq, i) => (
                          <div key={i} className={clsx('flex items-center gap-2 rounded-xl px-2.5 py-1.5 text-[13.5px]', b.new_questions?.includes(qq) ? 'bg-[#DCFCE7]' : 'bg-mist')}>
                            {editing ? <Input className="h-8" value={qq} onChange={(e) => { const qs = [...(b.questions ?? [])]; qs[i] = e.target.value; setTexts({ ...texts, [l]: { ...b, questions: qs } }) }} />
                              : <span className="flex-1">{qq}</span>}
                            {b.new_questions?.includes(qq) && <StatusChip status="good">New</StatusChip>}
                          </div>
                        ))}
                        {editing && <Button size="sm" variant="ghost" onClick={() => setTexts({ ...texts, [l]: { ...b, questions: [...(b.questions ?? []), ''] } })}>Add a question</Button>}
                      </div>
                    </Section>
                  </div>
                ) : editing ? (
                  <div className="p-4"><Button size="sm" variant="secondary" onClick={() => setTexts({ ...texts, [l]: { result: '', questions: [] } })}>Write {LANG_LABEL[l]}</Button></div>
                ) : <EmptyState icon={XCircle} color="infection" title="Not written" hint="Patients choosing this language get no explanation for this test." />}
              </Card>
            )
          })}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <div className="mb-3 font-heading text-[16px]">Versions</div>
          <div className="space-y-2">
            {w.versions.map((v) => (
              <div key={v.version} className="flex items-center gap-3 rounded-xl bg-mist px-3 py-2">
                <span className={clsx('inline-flex size-9 items-center justify-center rounded-xl font-bold text-white', v.state === 'in_use' ? 'bg-good' : v.state === 'draft' ? 'bg-[#F59E0B]' : 'bg-text3')}>v{v.version}</span>
                <div className="flex-1 leading-tight text-[13.5px]"><b>{v.state === 'in_use' ? 'In use' : v.state === 'draft' ? 'Draft' : 'Earlier'}</b>
                  <div className="text-[12.5px] text-text3">{v.approved_by ? `Approved by ${v.approved_by}` : 'Not approved'} · {fmtDate(v.at)}</div></div>
                <span className="text-[12px] uppercase text-text3">{v.languages.join(' · ')}</span>
              </div>
            ))}
            {!w.versions.length && <div className="text-[13px] text-text3">No versions yet</div>}
          </div>
        </Card>
        <Card className="p-4">
          <div className="mb-3 font-heading text-[16px]">Automatic checks</div>
          <div className="space-y-2">
            {w.checks.map((ch) => (
              <div key={ch.label} className={clsx('flex items-center gap-2 rounded-xl px-3 py-2 text-[14px]', ch.passed ? 'bg-good-bg' : 'bg-watch-bg')}>
                {ch.passed ? <CircleCheck className="size-5 text-good" /> : <XCircle className="size-5 text-watch" />}{ch.label}
              </div>
            ))}
          </div>
        </Card>
      </div>

      {editing ? (
        <Card className="sticky bottom-4 z-10 flex justify-end gap-2 px-5 py-3.5 shadow-lg">
          <Button variant="secondary" onClick={() => { setEditing(false); setTexts(w.languages) }}>Cancel</Button>
          <Button icon={Save} loading={save.isPending} onClick={() => save.mutate()}>Save draft</Button>
        </Card>
      ) : draft ? (
        <>
          <div className="flex justify-end"><Button variant="ghost" icon={Trash2} loading={discard.isPending} onClick={() => discard.mutate()}>Discard draft</Button></div>
          {w.status === 'in_review' ? (
            hasRole('pathologist') ? <ApprovalBar who={me?.full_name ?? ''} role="Second pathologist" primary="Approve wording" primaryIcon={ShieldCheck} loading={approve.isPending} onPrimary={() => approve.mutate()} />
              : <Card className="flex items-center gap-2 p-4 text-[14px]"><CheckCircle2 className="size-5 text-[#8B5CF6]" />Waiting for a second pathologist. Patients keep version {inUse?.version ?? '—'}.</Card>
          ) : (
            <ApprovalBar who={me?.full_name ?? ''} role="Pathologist" primary="Send for approval" primaryIcon={Send} loading={submit.isPending} onPrimary={() => submit.mutate()} />
          )}
        </>
      ) : null}
    </>
  )
}

function Section({ label, children }: { label: string; children: React.ReactNode }) {
  return <div><div className="mb-1 text-[12px] font-semibold uppercase tracking-wide text-text3">{label}</div>{children}</div>
}

/** Shows {value} / {range} slots as coloured pills. */
function Filled({ text }: { text: string }) {
  const parts = text.split(/(\{[a-z]+\})/g)
  return (
    <p className="text-[14.5px] leading-7">
      {parts.map((p, i) => /^\{[a-z]+\}$/.test(p)
        ? <span key={i} className="mx-0.5 rounded-md bg-[#F1EAFF] px-1.5 py-0.5 text-[12.5px] font-semibold text-[#6d28d9]">{p.slice(1, -1)}</span>
        : <Fragment key={i}>{p}</Fragment>)}
    </p>
  )
}
