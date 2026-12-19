/** Response shapes of the /eldercare API (backend/app/modules/eldercare.py). */
import type { Approval } from '../../lib/types'

export type HomeState = 'alert' | 'check_in' | 'offline' | 'paused' | 'learning' | 'all_well' | 'installing'
export type Verdict = 'unmarked' | 'real' | 'false' | 'unknown'
export type Hours = { from: string; to: string }

// ---- Homes (P01)
/** One home as `/eldercare/homes` lists it; also the `home` of every per-home page. */
export type Home = {
  id: string; status: string; state: HomeState; resident: string; age: number | null; sex: string | null; phone: string | null
  address_line: string; city: string | null; installed_at: string | null; baseline_ready_at: string | null; patient_id: string
  open_alert: { id: string; home_id: string; kind: string; raised_at: string; voice_check: string } | null; open_alerts: number
  last_activity: { at: string; room: string | null } | null; sensors: { total: number; low: number; offline: number }
  pause: { ends_at: string | null; paused_by: string } | null; learning_day: number | null
}
export type HomeList = { items: Home[]; counts: Record<HomeState, number>; notice: string }

// ---- Home today (P02)
export type Box = { serial_no: string; firmware: string | null; status: string; last_seen_at: string | null; sim_number: string | null }
export type RoomSensor = { id: string; room_id: string | null; kind: string; serial_no: string | null; battery_pct: number | null; signal_pct: number | null; status: string; last_seen_at: string | null }
export type Room = { id: string; name: string; kind: string }
export type DaySummary = { day: string; active_minutes: number | null; sleep_hours: number | null; reminders_taken: number | null; reminders_missed: number | null; alerts_count: number | null }
export type HomeToday = Home & {
  rooms: (Room & { sensors: RoomSensor[]; last_activity: string | null })[]
  box: Box | null
  timeline: { room: string; kind: string; hours: number[] }[]
  reminders: { id: string; label: string; time_of_day: string; due_at: string | null; status: string | null; confirmed_at: string | null; confirmed_by: string | null }[]
  yesterday: (DaySummary & { id: string; home_id: string; summary_bn: string | null; summary_en: string | null }) | null
  now_hour: number; notice: string
}

// ---- Alert in progress (P03)
export type Contact = { id: string; full_name: string; relation: string | null; phone: string | null; position: number; reach_by: string[]; available_hours: Hours }
export type AlertStep = { step_no: number; channel: string; sent_at: string | null; responded_at: string | null; response: string | null; contact_id: string | null; full_name: string | null; relation: string | null; phone: string | null }
export type Alert = {
  id: string; org_id: string; home_id: string; kind: string; raised_at: string; trigger_event_id: number | null; voice_check: string; status: string
  outcome: Verdict | null; outcome_note: string | null; closed_by_user_id: string | null; closed_at: string | null
  address_line: string; resident: string; resident_phone: string | null; closed_by: string | null; kind_label: string
  steps: AlertStep[]; contacts: Contact[]; next_contact: Contact | null
  trigger: { occurred_at: string; value: Record<string, unknown> | null; room: string | null; sensor: string | null } | null
  minutes_open: number; current_step: number; anyone_answered: boolean; notice: string
}

// ---- Past alerts (P04)
export type PastAlert = {
  id: string; kind: string; raised_at: string; closed_at: string | null; voice_check: string; status: string; outcome: Verdict | null; outcome_note: string | null
  home_id: string; address_line: string; resident: string; closed_by: string | null; answered_at: string | null; kind_label: string; verdict: Verdict; answer_minutes: number | null
}
export type PastAlerts = {
  items: PastAlert[]; counts: Record<Verdict, number>
  /** Either one home with repeated false alerts, or (`resident` null) one kind across `homes` homes. */
  pattern: { home_id: string; resident: string | null; homes?: number; kind: string; count: number } | null
}

// ---- Install (P05)
export type InstallSensor = { id: string; kind: string; serial_no: string; room: string | null; status: string; battery_pct: number | null; signal_pct: number | null; passed: boolean | null; tested_at: string | null }
export type Install = {
  home: Home; steps: { key: string; label: string; status: string; done_at: string | null; done_by: string | null }[]; current: number
  sensors: InstallSensor[]; next_test: string | null; all_passed: boolean; rooms: Room[]
}

// ---- Sensors (P06)
export type Sensors = {
  home: Home; sensors: (Omit<RoomSensor, 'room_id'> & { room: string | null })[]; box: Box | null
  sms_fallback: boolean; offline_steps: string[]; battery_steps: string[]
}

// ---- Routine (P07)
export type Sensitivity = 'low' | 'normal' | 'high'
export type Routine = {
  home: Home; learning: boolean; learning_day: number | null; learning_days: number
  baseline: {
    id: string; home_id: string; computed_at: string; usual_wake: string | null; usual_sleep: string | null; quiet_periods: (Hours & { label: string })[]
    inactivity_limit_min: number | null; sensitivity: Sensitivity; set_by_user_id: string | null
  } | null
  averages: { active: number | null; sleep: number | null; days: number }; activity_curve: number[]
  limits: { key: string; label: string; value: string; unit: string; leads_to: HomeState }[]; sensitivity: Sensitivity
}

// ---- People to alert (P08)
export type Contacts = {
  home: Home; items: (Contact & { user_id: string | null; is_care_desk: boolean })[]
  night_gap: boolean; night_gap_hours: string; notice: string; sms_fallback: string
}

// ---- Monthly summary (P09)
export type Monthly = {
  home: Home; month: string; days: DaySummary[]
  weeks: { week_start: string; days: number; sleep: number; active: number; taken: number; missed: number; alerts: number; learning: boolean }[]
  sleep_avg: number | null; taken: number; missed: number; alerts: number; draft: string | null; draft_bn: string | null; check_this: string[]
  status: 'draft' | 'sent'; approval: Omit<Approval, 'decision'> | null
}

// ---- Consent (P10)
export type ConsentRecord = { id: string; given_by: string; method: string; language: string | null; wording_shown: string | null; given_at: string; withdrawn_at: string | null; recorded_by: string | null }
export type Consent = {
  home: Home; consents: ConsentRecord[]; current: ConsentRecord | null
  pauses: { id: string; paused_by: string; started_at: string; ends_at: string | null; reason: string | null; state: 'active' | 'ended_early' | 'ended_on_time' }[]
  family: { full_name: string; relation: string; linked_at: string }[]; withdraw_how: string[]
}
