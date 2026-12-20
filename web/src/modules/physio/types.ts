/** Response shapes of the /physio API (backend/app/modules/physio.py). */

// ---- Tasks (P07) — rows of core.task for this module
export type Task = {
  id: string; kind: string; title: string; detail: string | null; priority: string; status: string; created_at: string; due_at: string | null
  closed_at: string | null; outcome: string | null; subject_table: string | null; subject_id: string | null
  patient_id: string | null; patient: string | null; phone: string | null; closed_by: string | null
}
export type SessionBrief = { id: string; started_at: string; status: string; pain_score: number | null; difficulty: string | null }
export type TaskDetail = Task & {
  programme_id: string | null; condition: string | null; last_sessions: SessionBrief[]
  evidence: { label: string; source: string }[]; calls: unknown[]
}
export type Tasks = { items: TaskDetail[]; counts: { high_pain: number; range_drop: number; missed_sessions: number }; closed_count: number }

// ---- Patients (P01)
export type PatientRow = {
  programme_id: string; programme_status: string; condition: string | null; starts_on: string; patient_id: string; name: string; phone: string | null; mrn: string | null
  age: number | null; sessions_planned: number; sessions_done: number; rom_trend: number[]; target_angle: number | null; exercise: string | null
  last_pain: number | null; last_session_at: string | null; flag: string; task_id: string | null
}
export type Overview = {
  stats: { patients: number; open_tasks: number; sessions_week: number; planned_week: number; high_pain: number }
  tasks: Task[]; patients: PatientRow[]
}

// ---- Programmes
export type Programme = {
  id: string; org_id: string; patient_id: string; prescribed_by_user_id: string | null; condition: string | null; starts_on: string; ends_on: string | null
  status: string; consent_id: string | null; note: string | null; created_at: string; updated_at: string; prescribed_by: string | null
}
export type ProgrammeExercise = {
  programme_exercise_id: string; position: number; sets: number; repetitions: number; hold_seconds: number | null; target_angle: number | null; side: string
  days_of_week: number[]; exercise_id: string; key: string; name: string; name_bn: string | null; drawing_key: string | null; body_region: string | null
  joints_measured: string[]; angle_min: number | null; angle_max: number | null; camera_position: string | null
}

// ---- Patient progress (P02); the fields after `task` are missing when the patient has no programme
export type DayState = 'done' | 'partial' | 'high_pain' | 'missed' | 'today' | 'rest' | 'before' | 'future'
export type ProgressSession = { session_id: string; started_at: string; status: string; pain_score: number | null; difficulty: string | null; best_angle: number | null; reps_ok: number; reps: number; day: string }
export type PatientProgress = {
  patient: { id: string; full_name: string; mrn: string | null; phone: string | null; sex: string | null; preferred_language: string | null; age: number | null }
  programme: Programme | null; exercises: ProgrammeExercise[]; sessions: ProgressSession[]
  grid: { week_start: string; days: { day: string; state: DayState; session_id: string | null; pain: number | null }[] }[]
  weeks: { week_start: string; sessions_planned: number; sessions_done: number; best_angle: number | null; average_pain: number | null }[]
  notes: { id: string; body: string; created_at: string; author: string }[]
  task: { id: string; kind: string; title: string; detail: string | null; priority: string; created_at: string } | null
  exercise_id?: string | null; target_angle?: number | null; first_angle?: number | null; last_angle?: number | null; today_done?: boolean
}

// ---- Prescribe (P03)
export type ProgrammeEdit = {
  patient: { id: string; full_name: string; preferred_language: string | null }
  programme: Programme | null; exercises: ProgrammeExercise[]
  reminders: { time_of_day: string; days_of_week: number[]; enabled: boolean }[]
  sent: { decided_at: string; by: string } | null
  library: { id: string; key: string; name: string; name_bn: string | null; body_region: string | null; drawing_key: string | null; default_target_angle: number | null; default_hold_seconds: number | null }[]
  limits: { high_pain: string; range_drop: string; missed_days: string }
}
export type ProgrammeSaved = { id: string; status: 'draft_saved'; saved_at: string }
export type ProgrammeSent = { id: string; status: 'sent'; sent_by: string; sent_at: string }

// ---- Exercise library & set-up (P04, P05)
export type ExerciseState = 'limits_not_set' | 'not_in_use' | 'ready'
export type LibraryExercise = {
  id: string; key: string; name: string; name_bn: string | null; body_region: string | null; joints_measured: string[]; drawing_key: string | null; is_active: boolean
  angle_min: number | null; angle_max: number | null; default_target_angle: number | null; default_hold_seconds: number | null; camera_position: string | null
  patients: number; state: ExerciseState
  /** Recorded with the phone camera (drawing_key "rec:<id>"); a draft until approved (is_active). */
  recorded: boolean; gif_url: string
}
export type Library = { items: LibraryExercise[]; joints: string[] }
export type Cue = { id: string; cue_key: string; text_en: string; text_bn: string | null; text_hi: string | null; has_audio: boolean }
export type Exercise = Omit<LibraryExercise, 'patients' | 'state'> & {
  org_id: string; created_at: string; updated_at: string; settings_updated_at: string | null; updated_by: string | null; cues: Cue[]; state: Exclude<ExerciseState, 'not_in_use'>
}

// ---- Session detail (P06)
export type Rep = { session_set_id: string; rep_no: number; side: string | null; peak_angle: number | null; hold_ms: number | null; within_limits: boolean; cue_key: string | null }
export type SessionSet = { id: string; programme_exercise_id: string; set_no: number; repetitions_done: number | null; rest_seconds: number | null; reps: Rep[] }
export type SessionExercise = {
  programme_exercise_id: string; name: string; name_bn: string | null; drawing_key: string | null; target_angle: number | null; planned_sets: number; planned_reps: number
  state: 'not_done' | 'partial' | 'done'; best_angle: number | null; sets: SessionSet[]; left_best: number | null; right_best: number | null; not_counted: number
}
export type Session = {
  id: string; programme_id: string; device_id: string | null; started_at: string; ended_at: string | null; status: string; pain_score: number | null; difficulty: string | null
  synced_at: string | null; patient_id: string; condition: string | null; patient: string; phone: string | null; minutes: number | null
  exercises: SessionExercise[]; prev_id: string | null; next_id: string | null; high_pain: boolean
}

// ---- Clinic results (P08)
export type Results = {
  weekly: { week: string; planned: number | null; done: number; in_progress?: boolean }[]
  by_programme: { condition: string | null; patient: string; first_angle: number | null; last_angle: number | null; weeks: number; avg_pain: number | null; done: number | null; planned: number | null; change: number | null; stage: string; adherence: number | null }[]
  adherence: number | null; avg_change: number; open_tasks: number
}

// ---- Settings (P09)
export type Language = 'bn' | 'en' | 'hi'
export type ClinicSettings = {
  languages: Language[]; default_reminder_time: string | null; on_phone_statement: string | null; updated_at: string | null
  staff: { id: string; full_name: string; phone: string | null; roles: string[] }[]
  limits: { key: string; label: string; value: string; unit: string }[]
  review_day: string; quiet_hours: { from: string; to: string }; new_tasks_to: string
}
