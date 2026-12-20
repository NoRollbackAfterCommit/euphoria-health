/**
 * The computer's camera and the on-device pose model (MediaPipe Pose Landmarker, lite), for recording a new exercise.
 * Everything runs in the browser: the WebAssembly runtime is bundled from @mediapipe/tasks-vision and the model is
 * served by the portal itself (web/public/models/pose_landmarker_lite.task), so no picture and no request leaves the
 * hospital network. Only landmarks come out of here; the video stays in the <video> element and is never stored.
 *
 * Loaded only by the recording page (a lazy route), so the pose model code is not in any other page's bundle.
 */
import type { PoseLandmarker } from '@mediapipe/tasks-vision'
import wasmBinaryPath from '@mediapipe/tasks-vision/wasm/vision_wasm_internal.wasm?url'
import wasmLoaderPath from '@mediapipe/tasks-vision/wasm/vision_wasm_internal.js?url'
import { poseFromLandmarks, syntheticPose, type BodyPose } from './recording'

export const MODEL_URL = `${import.meta.env.BASE_URL}models/pose_landmarker_lite.task`

/** Why the camera or the model cannot be used. */
export type CameraError = 'unsupported' | 'insecure' | 'denied' | 'no_camera' | 'busy' | 'model' | 'other'

export class CameraProblem extends Error {
  readonly kind: CameraError
  constructor(kind: CameraError, detail?: string) {
    super(detail ?? kind)
    this.kind = kind
  }
}

/** A live source of poses: the camera with the pose model, or (development only) a simulated person. */
export type PoseSource = {
  /** Image width / height. */
  aspect: number
  /** Landmarks for the newest frame (mirrored like the selfie view), null when no person is found, undefined when there is no new frame yet. */
  detect(now: number): BodyPose | null | undefined
  stop(): void
}

function cameraError(e: unknown): CameraProblem {
  const name = e instanceof DOMException || e instanceof Error ? e.name : ''
  if (name === 'NotAllowedError' || name === 'SecurityError') return new CameraProblem('denied')
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return new CameraProblem('no_camera')
  if (name === 'NotReadableError' || name === 'AbortError') return new CameraProblem('busy')
  return new CameraProblem('other', e instanceof Error ? e.message : String(e))
}

async function loadModel(): Promise<PoseLandmarker> {
  // Check the model is really there: a missing file would otherwise come back as the portal's index.html.
  const head = await fetch(MODEL_URL, { method: 'HEAD' }).catch(() => null)
  if (!head?.ok || (head.headers.get('content-type') ?? '').includes('text/html')) throw new CameraProblem('model', 'The pose model file is not on this server')
  const { PoseLandmarker } = await import('@mediapipe/tasks-vision')
  const fileset = { wasmLoaderPath, wasmBinaryPath }
  const make = (delegate: 'GPU' | 'CPU') => PoseLandmarker.createFromOptions(fileset, {
    baseOptions: { modelAssetPath: MODEL_URL, delegate },
    runningMode: 'VIDEO',
    numPoses: 1,
    minPoseDetectionConfidence: 0.5,
    minPosePresenceConfidence: 0.5,
    minTrackingConfidence: 0.5,
  })
  try {
    return await make('GPU')
  } catch {
    try {
      return await make('CPU')
    } catch (e) {
      throw new CameraProblem('model', e instanceof Error ? e.message : String(e))
    }
  }
}

/** Opens the camera into `video` (asks permission) and loads the pose model. Throws CameraProblem. */
export async function openCamera(video: HTMLVideoElement): Promise<PoseSource> {
  if (!window.isSecureContext) throw new CameraProblem('insecure')
  if (!navigator.mediaDevices?.getUserMedia) throw new CameraProblem('unsupported')
  let stream: MediaStream
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' }, audio: false })
  } catch (e) {
    throw cameraError(e)
  }
  const stopStream = () => stream.getTracks().forEach((t) => t.stop())
  let landmarker: PoseLandmarker
  try {
    video.srcObject = stream
    video.muted = true
    video.playsInline = true
    await video.play()
    landmarker = await loadModel()
  } catch (e) {
    stopStream()
    video.srcObject = null
    throw e instanceof CameraProblem ? e : cameraError(e)
  }
  let lastVideoTime = -1, lastTs = 0
  const aspect = () => (video.videoWidth && video.videoHeight ? video.videoWidth / video.videoHeight : 4 / 3)
  return {
    get aspect() {
      return aspect()
    },
    detect(now: number) {
      if (video.readyState < 2 || video.currentTime === lastVideoTime) return undefined
      lastVideoTime = video.currentTime
      // Timestamps must increase strictly.
      const ts = Math.max(now, lastTs + 1)
      lastTs = ts
      const res = landmarker.detectForVideo(video, ts)
      const lms = res.landmarks[0]
      return lms ? poseFromLandmarks(lms, aspect(), true) : null
    },
    stop() {
      stopStream()
      video.srcObject = null
      landmarker.close()
    },
  }
}

/**
 * Development only (`?simulate` on the dev server): a seated person bending the knee twice, so the page can be tried
 * and tested without a camera or a person in front of it.
 */
export function simulatedSource(): PoseSource {
  const t0 = performance.now()
  let last = 0
  return {
    aspect: 4 / 3,
    detect(now: number) {
      if (now - last < 66) return undefined
      last = now
      const t = (now - t0) / 1000
      const cycle = (t % 2.4) / 2.4
      const v = 10 + 80 * (0.5 - 0.5 * Math.cos(2 * Math.PI * cycle))
      const p = syntheticPose('knee', v, 4 / 3)
      // Centre the figure in the wide picture.
      for (const l of Object.values(p.points)) l.x += 0.25
      return p
    },
    stop() {},
  }
}
