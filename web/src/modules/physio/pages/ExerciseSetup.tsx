import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BadgeCheck, Camera, CheckCircle2, Languages, Ruler, Save, TriangleAlert, Undo2, Video, Volume2, VolumeX } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Async, BackLink, Button, Card, Field, Input, PageTitle, Panel, SampleDataChip, StatusChip, Textarea, clsx } from '../../../components/ui'
import { useResetOn } from '../../../lib/hooks'
import { api, post, put } from '../../../lib/api'
import { IfCan } from '../../../lib/auth'
import { fmtDateTime } from '../../../lib/format'
import { ExerciseFigure, FigureShare } from '../lib'
import type { Cue, Exercise } from '../types'

type LimitKey = 'angle_min' | 'angle_max' | 'default_target_angle' | 'default_hold_seconds'
type SetupForm = Record<LimitKey, number | string> & { camera_position: string; cues: Cue[] }

export function ExerciseSetup() {
  const { id } = useParams()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['physio', 'exercise', id], queryFn: () => api<Exercise>(`/physio/exercises/${id}`) })
  const [form, setForm] = useState<SetupForm | null>(null)
  const [spoken, setSpoken] = useState<Record<string, boolean>>({})
  const reset = () => q.data && setForm({ angle_min: q.data.angle_min ?? '', angle_max: q.data.angle_max ?? '', default_target_angle: q.data.default_target_angle ?? '', default_hold_seconds: q.data.default_hold_seconds ?? '', camera_position: q.data.camera_position ?? '', cues: q.data.cues.map((c) => ({ ...c })) })
  useResetOn([q.data], reset)
  const num = (v: number | string | null) => (v === '' || v == null ? null : Number(v))
  const save = useMutation({
    mutationFn: () => put(`/physio/exercises/${id}`, { angle_min: num(form!.angle_min), angle_max: num(form!.angle_max), default_target_angle: num(form!.default_target_angle), default_hold_seconds: num(form!.default_hold_seconds), camera_position: form!.camera_position, cues: form!.cues }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['physio'] }),
  })
  const approve = useMutation({ mutationFn: () => post(`/physio/exercises/${id}/approve`, {}), onSuccess: () => qc.invalidateQueries({ queryKey: ['physio'] }) })
  const dirty = form && q.data && JSON.stringify([form.angle_min, form.angle_max, form.default_target_angle, form.default_hold_seconds, form.camera_position, form.cues]) !==
    JSON.stringify([q.data.angle_min ?? '', q.data.angle_max ?? '', q.data.default_target_angle ?? '', q.data.default_hold_seconds ?? '', q.data.camera_position ?? '', q.data.cues])
  return (
    <Async q={q}>{(e) => !form ? null : (
      <div className="space-y-5">
        <BackLink to="/physio/exercises" label="exercise library" />
        <PageTitle title={e.name} subtitle={`${e.name_bn ?? ''} · ${e.body_region ?? ''}`}
          actions={<><SampleDataChip />{e.state === 'ready' ? <StatusChip status="good" icon={CheckCircle2}>Ready</StatusChip> : <StatusChip status="watch" icon={TriangleAlert}>Limits not set</StatusChip>}{e.recorded && <StatusChip status={e.is_active ? 'info' : 'watch'} icon={Video}>{e.is_active ? 'Recorded' : 'Recorded draft'}</StatusChip>}{dirty && <StatusChip status="info">Unsaved changes</StatusChip>}</>} />
        {e.recorded && !e.is_active && (
          <IfCan module="physio" action="approve" waitingFor="a physiotherapist">
            <div className="flex flex-wrap items-center gap-3 rounded-[10px] border border-claims-500/40 bg-claims-100 px-5 py-3.5 text-[14px]">
              <Video className="size-5 text-claims-700" /><span>Recorded with a camera (phone app or portal). Check the movement, limits and cues, then approve it so it can be prescribed.</span>
              <Button className="ml-auto" icon={BadgeCheck} loading={approve.isPending} onClick={() => approve.mutate()}>Approve for use</Button>
            </div>
          </IfCan>
        )}
        {approve.error && <p className="text-critical text-[13px]">{approve.error.message}</p>}
        <div className="grid gap-5 lg:grid-cols-[300px_1fr]">
          <Card className="p-5">
            <ExerciseFigure drawing={e.drawing_key} size={260} />
            <div className="mt-3"><FigureShare url={e.gif_url} name={e.name} /></div>
            <div className="mt-4 flex items-start gap-3 rounded-lg bg-eldercare-100 p-3"><Camera className="mt-0.5 size-5 text-eldercare-700" /><div><div className="text-[13px] font-semibold text-eldercare-700">Camera position</div><Input className="mt-1" value={form.camera_position} onChange={(ev) => setForm({ ...form, camera_position: ev.target.value })} /></div></div>
            {e.updated_by && <div className="mt-3 text-[12.5px] text-text3">Last set by {e.updated_by}, {fmtDateTime(e.settings_updated_at)}</div>}
          </Card>
          <div className="space-y-5">
            <Panel title="Angle limits" icon={Ruler} color="physio">
              <div className="grid gap-3 sm:grid-cols-4">
                {([['angle_min', 'Lowest', '°'], ['angle_max', 'Highest', '°'], ['default_target_angle', 'Default target', '°'], ['default_hold_seconds', 'Hold', 's']] as const).map(([k, l, u]) => (
                  <Field key={k} label={l} error={k === 'angle_max' && form.angle_min !== '' && form.angle_max !== '' && Number(form.angle_min) >= Number(form.angle_max) ? 'Must be above the lowest' : undefined}>
                    <div className="relative"><Input type="number" placeholder={u === '°' ? '[ANGLE]' : '[LIMIT]'} value={form[k]} onChange={(ev) => setForm({ ...form, [k]: ev.target.value })} className={clsx('pr-8 text-[15px] font-semibold', form[k] === '' && 'border-dashed border-watch')} /><span className="absolute right-3 top-2 text-text3">{u}</span></div>
                  </Field>
                ))}
              </div>
              <p className="mt-2 text-[12.5px] text-text3">A repetition outside these limits is not counted. Clinical values are set by the physiotherapist.</p>
            </Panel>
            <Panel title="Cues" icon={Languages} color="physio">
              <div className="grid grid-cols-[110px_1fr_1fr_1fr_44px] gap-2 text-[12.5px] font-semibold text-text3"><span /><span>বাংলা</span><span>हिंदी</span><span>English</span><span /></div>
              <div className="mt-1 space-y-2">
                {form.cues.map((c, i: number) => {
                  const on = spoken[c.cue_key] ?? true
                  const set = (k: string, v: string) => setForm({ ...form, cues: form.cues.map((x, j: number) => (j === i ? { ...x, [k]: v } : x)) })
                  return (
                    <div key={c.cue_key} className="grid grid-cols-[110px_1fr_1fr_1fr_44px] items-start gap-2">
                      <span className="rounded-lg bg-physio-100 px-2 py-2 text-[12.5px] font-semibold text-physio-700">{c.cue_key.replace('_', ' ')}</span>
                      {(['text_bn', 'text_hi', 'text_en'] as const).map((k) => <Textarea key={k} className={clsx('min-h-10 text-[13.5px]', !c[k] && 'border-dashed border-critical bg-critical-bg/40')} placeholder="Empty" value={c[k] ?? ''} onChange={(ev) => set(k, ev.target.value)} />)}
                      <button onClick={() => setSpoken({ ...spoken, [c.cue_key]: !on })} title={on ? 'Spoken cue on' : 'Spoken cue off'} className={clsx('inline-flex size-10 items-center justify-center rounded-lg cursor-pointer', on ? 'bg-physio-500 text-white' : 'bg-mist text-text3')}>{on ? <Volume2 className="size-4" /> : <VolumeX className="size-4" />}</button>
                    </div>
                  )
                })}
              </div>
              {form.cues.some((c) => !c.text_bn || !c.text_hi || !c.text_en) && <p className="mt-2 text-[13px] text-critical">A cue is empty in one language.</p>}
            </Panel>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" icon={Undo2} disabled={!dirty} onClick={reset}>Discard changes</Button>
              <Button  icon={Save} loading={save.isPending} disabled={!dirty} onClick={() => save.mutate()}>Save set-up</Button>
            </div>
            {save.error && <p className="text-right text-critical text-[13px]">{save.error.message}</p>}
          </div>
        </div>
      </div>
    )}</Async>
  )
}
