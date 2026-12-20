import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, FlaskConical, Lock, Plus, Send, Siren, Trash2, Volume2 } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApprovalBar, Async, BackLink, Button, Card, Input, LocalAIBadge, Panel, Select, StatusChip, Textarea, Toggle, clsx, statusTone } from '../../../components/ui'
import { api, post, put } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'

type Ans = { id?: string; key: string; label_en: string; label_bn: string | null; label_hi: string | null; is_red_flag: boolean; then_action: string; _new?: boolean }
type Q = {
  id: string; script_id: string; position: number; text_en: string; text_bn: string | null; text_hi: string | null; version_no: number; version_status: string
  condition: string; answers: Ans[]; translations: Record<'bn' | 'hi', { text: string; state: 'checked' | 'drafted' }>; editable: boolean; no_match_rule: string
}
type Test = { matched: { label_en: string } | null; result: string; what_happens: string; confidence: number; is_red_flag?: boolean }

export function EditQuestion() {
  const { id = '' } = useParams()
  const q = useQuery({ queryKey: ['aftercare', 'question', id], queryFn: () => api<Q>(`/aftercare/questions/${id}`) })
  return <Async q={q}>{(d) => <Editor key={d.id + d.version_status} d={d} />}</Async>
}

const speak = (text: string, lang: string) => {
  if (!('speechSynthesis' in window)) return
  const u = new SpeechSynthesisUtterance(text)
  u.lang = { en: 'en-IN', bn: 'bn-IN', hi: 'hi-IN' }[lang] ?? 'en-IN'
  window.speechSynthesis.speak(u)
}

function Editor({ d }: { d: Q }) {
  const nav = useNavigate()
  const qc = useQueryClient()
  const { me } = useAuth()
  const [text, setText] = useState({ en: d.text_en, bn: d.translations.bn.text, hi: d.translations.hi.text })
  const [checked, setChecked] = useState({ bn: d.translations.bn.state === 'checked', hi: d.translations.hi.state === 'checked' })
  const [answers, setAnswers] = useState<Ans[]>(d.answers)
  const [reason, setReason] = useState('')
  const [reply, setReply] = useState('')
  const test = useMutation({ mutationFn: () => post<Test>(`/aftercare/questions/${d.id}/test-reply`, { text: reply }) })
  const save = useMutation({
    mutationFn: () => put(`/aftercare/questions/${d.id}`, { text_en: text.en, text_bn: text.bn, text_hi: text.hi, reason,
      answers: answers.map(({ _new, ...a }) => a) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['aftercare'] }); nav('/aftercare/scripts') },
  })
  const upd = (i: number, ch: Partial<Ans>) => setAnswers((a) => a.map((x, j) => (j === i ? { ...x, ...ch } : x)))

  return (
    <div className="space-y-5">
      <BackLink to="/aftercare/scripts" label="call scripts" />
      <div className="flex flex-wrap items-center gap-3">
        <span className="inline-flex size-9 items-center justify-center rounded-lg border border-line bg-white text-[15px] font-semibold tabular-nums text-aftercare-700">{d.position}</span>
        <div><h1 className="text-[21px] leading-7">Edit question {d.position}</h1><div className="text-[13.5px] text-text2">{d.condition}, version {d.version_no}</div></div>
        {!d.editable && <StatusChip status="neutral" icon={Lock}>Signed off — start a new version to edit</StatusChip>}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {(['en', 'bn', 'hi'] as const).map((l) => {
          const state = l === 'en' ? 'source' : checked[l] ? 'checked' : 'drafted'
          return (
            <Card key={l} className={clsx('p-4', state === 'drafted' && 'border-watch/60 bg-[#FFFAEB]')}>
              <div className="mb-2 flex items-center gap-2">
                <span className="font-semibold text-[16px]">{{ en: 'English', bn: 'বাংলা', hi: 'हिंदी' }[l]}</span>
                {state === 'checked' && <StatusChip status="good" icon={CheckCircle2}>Checked</StatusChip>}
                {state === 'drafted' && <LocalAIBadge label="Drafted by local AI" />}
                <button type="button" onClick={() => speak(text[l], l)} title="Hear the question" className="ml-auto inline-flex size-8 cursor-pointer items-center justify-center rounded-full bg-[#FAF0F4] text-[#B5527A] hover:bg-[#F2D5E1]"><Volume2 className="size-4" /></button>
              </div>
              <Textarea value={text[l]} disabled={!d.editable} onChange={(e) => setText({ ...text, [l]: e.target.value })} className="min-h-20 text-[16px]" />
              {state === 'drafted' && (
                <div className="mt-2 flex items-center gap-2"><StatusChip status="watch" icon={AlertTriangle}>Check this</StatusChip>
                  <Button size="sm" variant="secondary" onClick={() => setChecked({ ...checked, [l]: true })}>Mark checked</Button></div>
              )}
            </Card>
          )
        })}
      </div>

      <Panel title="Allowed answers" color="aftercare" icon={Siren}
        action={d.editable && <Button size="sm" variant="secondary" icon={Plus} onClick={() => setAnswers([...answers, { key: `answer_${answers.length + 1}`, label_en: '', label_bn: '', label_hi: '', is_red_flag: false, then_action: 'raise_task', _new: true }])}>Add an answer</Button>}>
        <div className="space-y-2">
          <div className="grid grid-cols-[1fr_1fr_1fr_80px_200px_36px] gap-2 px-2 text-[12px] font-semibold text-text3">
            <span>English</span><span>বাংলা</span><span>हिंदी</span><span>Red flag</span><span>Then</span><span />
          </div>
          {answers.map((a, i) => (
            <div key={a.id ?? i} className={clsx('grid grid-cols-[1fr_1fr_1fr_80px_200px_36px] items-center gap-2 rounded-lg p-2',
              a._new ? 'bg-[#ECFDF5] ring-1 ring-good/30' : a.is_red_flag ? 'bg-[#FDF2F2]' : 'bg-mist')}>
              <Input value={a.label_en} disabled={!d.editable} onChange={(e) => upd(i, { label_en: e.target.value })} />
              <Input value={a.label_bn ?? ''} disabled={!d.editable} onChange={(e) => upd(i, { label_bn: e.target.value })} />
              <Input value={a.label_hi ?? ''} disabled={!d.editable} onChange={(e) => upd(i, { label_hi: e.target.value })} />
              <Toggle checked={a.is_red_flag} onChange={(v) => d.editable && upd(i, { is_red_flag: v, then_action: v ? 'raise_task' : a.then_action })} />
              <Select value={a.then_action} disabled={!d.editable} onChange={(e) => upd(i, { then_action: e.target.value })}>
                <option value="continue">Next question</option><option value="raise_task">Task for a person</option><option value="end">End the call</option>
              </Select>
              <button type="button" disabled={!d.editable} onClick={() => setAnswers(answers.filter((_, j) => j !== i))} className="inline-flex size-9 cursor-pointer items-center justify-center rounded-lg text-text3 hover:bg-white hover:text-critical"><Trash2 className="size-4" /></button>
            </div>
          ))}
          <div className="grid grid-cols-[1fr_200px_36px] items-center gap-2 rounded-lg border border-dashed border-strong-line p-2 text-[13.5px] text-text2">
            <span className="flex items-center gap-2"><Lock className="size-4" />No match</span><span className="font-semibold">{d.no_match_rule}</span><span />
          </div>
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Test a reply" color="aftercare" icon={FlaskConical}>
          <div className="flex gap-2">
            <Input value={reply} onChange={(e) => setReply(e.target.value)} placeholder="হ্যাঁ, পা ফুলে আছে" onKeyDown={(e) => e.key === 'Enter' && reply && test.mutate()} />
            <Button disabled={!reply} loading={test.isPending} onClick={() => test.mutate()}>Test</Button>
          </div>
          {test.data && (
            <div className={clsx('mt-3 flex items-center gap-3 rounded-lg p-3', test.data.result === 'red_flag' ? clsx('border', statusTone.critical) : test.data.result === 'no_match' ? 'bg-watch-bg' : 'bg-good-bg')}>
              {test.data.result === 'red_flag' ? <Siren className="size-6" /> : test.data.result === 'no_match' ? <AlertTriangle className="size-6 text-watch" /> : <CheckCircle2 className="size-6 text-good" />}
              <div><div className="font-semibold">{test.data.matched ? `Matched “${test.data.matched.label_en}”` : 'No answer matched'}</div><div className="text-[13px] opacity-90">{test.data.what_happens}</div></div>
            </div>
          )}
        </Panel>
        <Panel title="Reason for the change" color="aftercare" icon={Send}
          action={d.editable && <Button size="sm" variant="ghost" onClick={() => nav('/aftercare/scripts')}>Discard changes</Button>}>
          <Textarea value={reason} disabled={!d.editable} onChange={(e) => setReason(e.target.value)} placeholder="Why this change is needed" className="min-h-20" />
        </Panel>
      </div>
      {d.editable && me && (
        <ApprovalBar who={me.full_name} role="script editor" primary="Send for sign-off" primaryIcon={Send} loading={save.isPending}
          onPrimary={() => save.mutate()} />
      )}
      {save.error && <div className="text-[13px] text-critical">{save.error.message}</div>}
    </div>
  )
}
