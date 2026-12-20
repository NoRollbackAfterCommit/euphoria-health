import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Camera, CameraOff, CircleStop, Lock, Repeat2, RotateCcw, Save, ShieldCheck, Smartphone, Video } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Button, Card, EmptyState, Field, Input, PageTitle, Panel, Select, StatusChip, Steps, Textarea, clsx, type Status } from '../../../components/ui'
import { post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { ExerciseFigure } from '../lib'
import { CameraProblem, openCamera, simulatedSource, type CameraError, type PoseSource } from '../poseCamera'
import {
  SKELETON, angleLimits, isMeasuredJoint, processRecording, RecordingProblem, viewState,
  type BodyPose, type RecordedExercise, type RecordingProblemReason, type TimedPose, type ViewState,
} from '../recording'

const MIN_SECONDS = 3, MAX_SECONDS = 15, COUNTDOWN = 3
const JOINTS = ['knee', 'hip', 'shoulder', 'elbow', 'ankle', 'wrist', 'spine', 'neck'] as const
const CATEGORIES: [string, string][] = [
  ['rom', 'Range of movement'], ['strength', 'Strength'], ['stretch', 'Stretch'], ['balance', 'Balance'],
  ['breathing', 'Breathing'], ['functional', 'Daily task'], ['neuro', 'Nerves'],
]

type Phase = 'intro' | 'starting' | 'live' | 'countdown' | 'recording' | 'review'

const cameraErrorText: Record<CameraError, { title: string; hint: string }> = {
  denied: { title: 'Camera access was blocked', hint: 'Allow the camera for this site in the browser (the camera icon in the address bar), then try again.' },
  no_camera: { title: 'No camera found', hint: 'Connect a webcam, or record the exercise on the phone app (Physio › Record exercise).' },
  busy: { title: 'The camera is in use', hint: 'Close other programs that use the camera (video calls), then try again.' },
  insecure: { title: 'The camera needs a secure connection', hint: 'Open the portal over https:// to use the camera.' },
  unsupported: { title: 'This browser cannot use the camera', hint: 'Use a current version of Chrome, Edge, Firefox or Safari.' },
  model: { title: 'The pose model did not load', hint: 'The pose model file is missing on this server or could not start. Ask IT to check web/public/models.' },
  other: { title: 'The camera did not start', hint: 'Try again. If it keeps failing, record the exercise on the phone app.' },
}

const problemText: Record<RecordingProblemReason, string> = {
  too_short: `Too short. Record at least ${MIN_SECONDS} seconds.`,
  no_movement: 'No clear movement was seen. Do the whole movement 2 or 3 times.',
  nobody: 'The camera could not see a whole person. Step back so the whole body is in view.',
}

const viewMeta: Record<ViewState, { label: string; status: Status }> = {
  ok: { label: 'Whole body in view', status: 'good' },
  feetOut: { label: 'Feet out of view: step back', status: 'watch' },
  partOut: { label: 'Part of the body is out of view', status: 'watch' },
  nobody: { label: 'No person detected', status: 'neutral' },
}

type Form = {
  name: string; name_bn: string; name_hi: string; body_region: string; category: string; joint: string
  angle_min: string; angle_max: string; hold_seconds: string; camera_position: string
  steps_en: string; steps_bn: string; steps_hi: string; cue: string
}
const emptyForm: Form = {
  name: '', name_bn: '', name_hi: '', body_region: '', category: 'rom', joint: 'knee', angle_min: '', angle_max: '', hold_seconds: '0',
  camera_position: '', steps_en: '', steps_bn: '', steps_hi: '', cue: '',
}

/** Draws the landmarks over the camera picture (same lines as the recorded figure, plus the trunk sides). */
function drawSkeleton(canvas: HTMLCanvasElement, pose: BodyPose | null, recording: boolean) {
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  const w = canvas.width, h = canvas.height
  ctx.clearRect(0, 0, w, h)
  if (!pose) return
  ctx.lineCap = 'round'
  ctx.lineWidth = Math.max(3, w / 220)
  ctx.strokeStyle = recording ? '#F87171' : '#4ADE80'
  for (const [a, b] of SKELETON) {
    const p = pose.points[a], q = pose.points[b]
    if (!p || !q || p.likelihood < 0.3 || q.likelihood < 0.3) continue
    ctx.beginPath()
    ctx.moveTo(p.x * w, p.y * h)
    ctx.lineTo(q.x * w, q.y * h)
    ctx.stroke()
  }
  ctx.fillStyle = '#FFFFFF'
  for (const l of Object.values(pose.points)) {
    if (l.likelihood < 0.3) continue
    ctx.beginPath()
    ctx.arc(l.x * w, l.y * h, Math.max(3, w / 260), 0, 2 * Math.PI)
    ctx.fill()
  }
}

/**
 * Record a new exercise with this computer's camera (P04b). The pose model runs in the browser; only body points are
 * kept, frame by frame, and turned into a stick figure here (the same steps as the phone app). The exercise is saved
 * as a draft that a physiotherapist approves before it can be prescribed.
 */
export function Record() {
  const { can } = useAuth()
  if (!can('physio', 'edit')) {
    return (
      <div className="space-y-5">
        <PageTitle title="Record an exercise" back={{ to: '/physio/exercises', label: 'exercise library' }} />
        <Card><EmptyState icon={Lock} color="physio" title="Your role cannot add exercises" hint="Recording a new exercise needs Physio edit rights. Ask a physiotherapist or an administrator." /></Card>
      </div>
    )
  }
  return <Recorder />
}

function Recorder() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const [params] = useSearchParams()
  const simulate = import.meta.env.DEV && params.has('simulate')
  const videoRef = useRef<HTMLVideoElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const sourceRef = useRef<PoseSource | null>(null)
  const framesRef = useRef<(TimedPose | null)[]>([])
  const phaseRef = useRef<Phase>('intro')
  const clockRef = useRef(0)
  const [phase, setPhaseState] = useState<Phase>('intro')
  const [aspect, setAspect] = useState(4 / 3)
  const [camError, setCamError] = useState<{ kind: CameraError; detail: string } | null>(null)
  const [problem, setProblem] = useState<RecordingProblemReason | null>(null)
  const [view, setView] = useState<ViewState>('nobody')
  const [elapsed, setElapsed] = useState(0)
  const [rec, setRec] = useState<RecordedExercise | null>(null)
  const [form, setForm] = useState<Form>(emptyForm)

  const setPhase = useCallback((p: Phase) => {
    phaseRef.current = p
    setPhaseState(p)
  }, [])

  const closeCamera = useCallback(() => {
    sourceRef.current?.stop()
    sourceRef.current = null
  }, [])
  useEffect(() => closeCamera, [closeCamera])

  const start = async () => {
    setCamError(null)
    setProblem(null)
    setPhase('starting')
    try {
      const src = simulate ? simulatedSource() : await openCamera(videoRef.current!)
      sourceRef.current = src
      setAspect(src.aspect)
      setPhase('live')
    } catch (e) {
      const p = e instanceof CameraProblem ? e : new CameraProblem('other', String(e))
      setCamError({ kind: p.kind, detail: p.message })
      setPhase('intro')
    }
  }

  const finish = useCallback(() => {
    const frames = framesRef.current
    framesRef.current = []
    try {
      const r = processRecording(frames, MIN_SECONDS)
      closeCamera()
      setRec(r)
      setForm((f) => ({
        ...f,
        joint: r.joint,
        angle_min: String(r.angleMin),
        angle_max: String(r.angleMax),
        hold_seconds: String(Math.min(30, Math.max(0, r.holdSeconds))),
        body_region: f.body_region || r.joint[0].toUpperCase() + r.joint.slice(1),
        camera_position: f.camera_position || (r.view === 'side' ? 'Side view, camera at hip height, about 2 m away' : 'Front view, camera at hip height, about 2 m away'),
      }))
      setPhase('review')
    } catch (e) {
      setProblem(e instanceof RecordingProblem ? e.reason : 'nobody')
      setPhase('live')
    }
  }, [closeCamera, setPhase])

  // The live loop: detect, draw, count down, record.
  const live = phase === 'live' || phase === 'countdown' || phase === 'recording'
  useEffect(() => {
    if (!live) return
    let raf = 0, lastUi = 0
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop)
      const src = sourceRef.current
      if (!src) return
      const ph = phaseRef.current
      const t = (now - clockRef.current) / 1000
      if (ph === 'countdown' && t >= COUNTDOWN) {
        clockRef.current = now
        framesRef.current = []
        setPhase('recording')
      } else if (ph === 'recording' && t >= MAX_SECONDS) {
        finish()
        return
      }
      const pose = src.detect(now)
      if (pose === undefined) return
      const canvas = canvasRef.current
      if (canvas) drawSkeleton(canvas, pose, ph === 'recording')
      if (phaseRef.current === 'recording') framesRef.current.push(pose ? { at: now - clockRef.current, pose } : null)
      if (now - lastUi > 150) {
        lastUi = now
        setView(viewState(pose))
        setElapsed((now - clockRef.current) / 1000)
      }
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [live, finish, setPhase])

  const countdown = () => {
    setProblem(null)
    clockRef.current = performance.now()
    setElapsed(0)
    setPhase('countdown')
  }

  const again = () => {
    setRec(null)
    setPhase('intro')
    void start()
  }

  const pickJoint = (j: string) => {
    setForm((f) => {
      if (!rec || !isMeasuredJoint(j)) return { ...f, joint: j }
      const [lo, hi] = angleLimits(rec.frames, j, rec.left)
      return { ...f, joint: j, angle_min: String(lo), angle_max: String(hi) }
    })
  }

  const num = (v: string) => (v.trim() === '' ? null : Number(v))
  const lines = (v: string) => v.split('\n').map((l) => l.trim()).filter(Boolean)
  const lo = num(form.angle_min), hi = num(form.angle_max), hold = num(form.hold_seconds)
  const limitError = lo != null && hi != null && lo >= hi ? 'Must be above the lowest' : undefined
  const rangeError = [lo, hi].some((v) => v != null && (!Number.isFinite(v) || v < 0 || v > 200)) ? 'Between 0 and 200°' : undefined
  const holdError = hold != null && (!Number.isInteger(hold) || hold < 0 || hold > 120) ? 'Whole seconds, 0 to 120' : undefined
  const canSave = !!rec && form.name.trim().length >= 2 && !limitError && !rangeError && !holdError

  const save = useMutation({
    mutationFn: () => {
      const r = rec!
      const steps: Record<string, string[]> = {}
      for (const [k, v] of [['en', form.steps_en], ['bn', form.steps_bn], ['hi', form.steps_hi]] as const) if (lines(v).length) steps[k] = lines(v)
      const t = (v: string) => v.trim() || null
      return post<{ id: string }>('/physio/exercises/recorded', {
        name: form.name.trim(), name_bn: t(form.name_bn), name_hi: t(form.name_hi), body_region: t(form.body_region),
        category: form.category, joint: form.joint, angle_min: lo, angle_max: hi, hold_seconds: hold, camera_position: t(form.camera_position),
        steps, cues: form.cue.trim() ? [{ cue_key: 'hold', text_en: form.cue.trim() }] : [],
        figure: r.figure,
        recording: { seconds: Math.round(r.seconds * 10) / 10, frames: r.framesSeen, kept_frames: r.framesKept, view: r.view },
      })
    },
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['physio'] })
      nav(`/physio/exercises/${res.id}`)
    },
  })

  const set = (k: keyof Form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [k]: e.target.value }))
  const stepIndex = phase === 'review' ? 2 : phase === 'countdown' || phase === 'recording' ? 1 : 0
  const left = Math.max(1, Math.ceil(COUNTDOWN - elapsed))

  return (
    <div className="space-y-5">
      <PageTitle title="Record an exercise" back={{ to: '/physio/exercises', label: 'exercise library' }}
        subtitle="Show the movement to the camera; it becomes an animated line figure. Saved as a draft until a physiotherapist approves it."
        actions={<StatusChip status="info" icon={ShieldCheck}>No video is stored or sent</StatusChip>} />
      <Card className="px-5 py-4"><Steps steps={['Camera', 'Record', 'Check and save']} current={stepIndex} color="physio" /></Card>

      <div className={clsx('grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px]', phase === 'review' && 'hidden')}>
        <div className="relative overflow-hidden rounded-[10px] bg-midnight" style={{ aspectRatio: String(aspect) }} data-testid="record-stage">
          <video ref={videoRef} className={clsx('absolute inset-0 size-full -scale-x-100 object-cover', !live && 'invisible')} muted playsInline aria-label="Camera preview" />
          <canvas ref={canvasRef} width={960} height={Math.round(960 / aspect)} className={clsx('absolute inset-0 size-full', !live && 'invisible')} aria-hidden />
          {!live && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-6 text-center text-white">
              {camError
                ? <><CameraOff className="size-8 text-[#FCA5A5]" /><div className="text-[16px] font-semibold">{cameraErrorText[camError.kind].title}</div><p className="max-w-md text-[14px] text-white/75">{cameraErrorText[camError.kind].hint}</p>
                  <Button variant="secondary" icon={RotateCcw} onClick={() => void start()}>Try again</Button></>
                : <><Camera className="size-8 text-white/80" /><div className="text-[16px] font-semibold">{phase === 'starting' ? 'Starting the camera and the pose model…' : 'The camera is off'}</div>
                  <p className="max-w-md text-[14px] text-white/70">The browser will ask to use the camera. The pose model runs on this computer.</p>
                  <Button icon={Camera} loading={phase === 'starting'} onClick={() => void start()}>Turn on the camera</Button></>}
            </div>
          )}
          {live && (
            <div className="absolute inset-x-0 top-3 flex justify-center">
              {phase === 'countdown' && <span className="rounded-full bg-black/55 px-6 py-2 text-[40px] font-semibold tabular-nums text-white" aria-live="assertive">{left}</span>}
              {phase === 'recording' && <span className="inline-flex items-center gap-2 rounded-full bg-black/55 px-4 py-2 text-[14px] font-semibold tabular-nums text-[#FCA5A5]" aria-live="polite"><span className="size-2.5 animate-pulse rounded-full bg-[#F87171]" />Recording {Math.floor(elapsed)} / {MAX_SECONDS} s</span>}
              {phase === 'live' && <span className="rounded-full bg-black/55 px-4 py-2 text-[14px] font-medium text-white">Whole body in view, then press Record</span>}
            </div>
          )}
          {live && <div className="absolute bottom-3 left-3"><StatusChip status={viewMeta[view].status}>{viewMeta[view].label}</StatusChip></div>}
        </div>

        <div className="space-y-4">
          <Panel title="Record" icon={Video} color="physio">
            {problem && <div role="alert" className="mb-3 rounded-lg border border-[#F7D9A8] bg-watch-bg px-3 py-2.5 text-[13.5px] font-medium text-watch">{problemText[problem]}</div>}
            {phase === 'recording'
              ? <Button className="w-full" size="lg" variant="danger" icon={CircleStop} disabled={elapsed < MIN_SECONDS} onClick={finish}>{elapsed < MIN_SECONDS ? 'Keep going…' : 'Stop'}</Button>
              : <Button className="w-full" size="lg" icon={Video} disabled={phase !== 'live'} loading={phase === 'countdown'} onClick={countdown}>Record ({MIN_SECONDS}–{MAX_SECONDS} s)</Button>}
            <ol className="mt-4 list-decimal space-y-1.5 pl-5 text-[13.5px] text-text2">
              <li>Place the camera at hip height, about 2 m away. Side view for knee, hip and ankle; front view for arms.</li>
              <li>Press Record. After a {COUNTDOWN} second count-down, do the whole movement 2 or 3 times, slowly.</li>
              <li>Press Stop (or it stops at {MAX_SECONDS} s). Check the figure and the limits, then save.</li>
            </ol>
          </Panel>
          <Card className="space-y-2 p-4 text-[13px] text-text2">
            <div className="flex items-start gap-2"><ShieldCheck className="mt-0.5 size-4 shrink-0 text-good" /><span>Only body points (15 per frame) are kept while recording. The picture never leaves this computer and nothing is saved until you press Save.</span></div>
            <div className="flex items-start gap-2"><Smartphone className="mt-0.5 size-4 shrink-0 text-text3" /><span>You can also record on the phone app: Physio › Record exercise.</span></div>
          </Card>
        </div>
      </div>

      {phase === 'review' && rec && (
        <div className="grid gap-5 lg:grid-cols-[320px_minmax(0,1fr)]">
          <div className="space-y-4">
            <Card className="p-5">
              <div className="flex justify-center"><ExerciseFigure figure={rec.figure} size={260} animate /></div>
              <div className="mt-3 flex flex-wrap justify-center gap-1.5">
                <StatusChip status="neutral">{rec.seconds.toFixed(1)} s recorded</StatusChip>
                <StatusChip status="neutral">{rec.figure.frames.length} key poses</StatusChip>
                <StatusChip status="neutral">{rec.view === 'side' ? 'Side view' : 'Front view'}</StatusChip>
                <StatusChip status="neutral">{rec.framesKept} of {rec.framesSeen} frames used</StatusChip>
              </div>
            </Card>
            <Button className="w-full" variant="secondary" icon={Repeat2} onClick={again}>Record again</Button>
          </div>
          <div className="space-y-4">
            <Panel title="Name" color="physio">
              <div className="grid gap-3 sm:grid-cols-3">
                <Field label="Name in English" error={form.name.trim().length === 1 ? 'At least 2 letters' : undefined}><Input value={form.name} onChange={set('name')} placeholder="e.g. Seated knee bend" required aria-required /></Field>
                <Field label="Name in Bengali (optional)"><Input value={form.name_bn} onChange={set('name_bn')} lang="bn" /></Field>
                <Field label="Name in Hindi (optional)"><Input value={form.name_hi} onChange={set('name_hi')} lang="hi" /></Field>
              </div>
            </Panel>
            <Panel title="What it works on" color="physio">
              <div className="grid gap-3 sm:grid-cols-3">
                <Field label="Body region"><Input value={form.body_region} onChange={set('body_region')} /></Field>
                <Field label="Category"><Select value={form.category} onChange={set('category')}>{CATEGORIES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Select></Field>
                <Field label="Joint measured" help={`Suggested from the recording: ${rec.joint} (${rec.left ? 'left' : 'right'} side)`}>
                  <Select value={form.joint} onChange={(e) => pickJoint(e.target.value)}>{JOINTS.map((j) => <option key={j} value={j}>{j[0].toUpperCase() + j.slice(1)}{isMeasuredJoint(j) ? '' : ' (not measured by camera)'}</option>)}</Select>
                </Field>
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-3">
                <Field label="Lowest" error={rangeError}><div className="relative"><Input type="number" min={0} max={200} value={form.angle_min} onChange={set('angle_min')} className="pr-8" /><span className="absolute right-3 top-2 text-text3">°</span></div></Field>
                <Field label="Highest" error={limitError ?? rangeError}><div className="relative"><Input type="number" min={0} max={200} value={form.angle_max} onChange={set('angle_max')} className="pr-8" /><span className="absolute right-3 top-2 text-text3">°</span></div></Field>
                <Field label="Hold at the top" error={holdError}><div className="relative"><Input type="number" min={0} max={120} step={1} value={form.hold_seconds} onChange={set('hold_seconds')} className="pr-8" /><span className="absolute right-3 top-2 text-text3">s</span></div></Field>
              </div>
              <p className="mt-2 text-[12.5px] text-text3">{isMeasuredJoint(form.joint) ? 'Filled in from the angles seen in the recording. Change them if needed.' : 'The camera does not measure this joint: set the limits by hand.'}</p>
            </Panel>
            <Panel title="Camera and steps" color="physio">
              <div className="space-y-3">
                <Field label="Camera position"><Input value={form.camera_position} onChange={set('camera_position')} /></Field>
                <Field label="Steps in English (optional, one per line)"><Textarea value={form.steps_en} onChange={set('steps_en')} /></Field>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Steps in Bengali (optional)"><Textarea value={form.steps_bn} onChange={set('steps_bn')} lang="bn" /></Field>
                  <Field label="Steps in Hindi (optional)"><Textarea value={form.steps_hi} onChange={set('steps_hi')} lang="hi" /></Field>
                </div>
                <Field label="Spoken cue at the top (optional)"><Input value={form.cue} onChange={set('cue')} placeholder="Hold it there." /></Field>
              </div>
            </Panel>
            {save.error && <p role="alert" className="text-[13px] text-critical">{save.error.message}</p>}
            <div className="flex flex-wrap items-center justify-end gap-2">
              <span className="mr-auto text-[13px] text-text3">Saved as a recorded draft. It can be prescribed once a physiotherapist approves it.</span>
              <Button variant="secondary" onClick={() => nav('/physio/exercises')}>Cancel</Button>
              <Button icon={Save} disabled={!canSave} loading={save.isPending} onClick={() => save.mutate()}>Save draft</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
