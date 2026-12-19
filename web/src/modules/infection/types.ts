/** Response shapes of the /infection API (backend/app/modules/infection.py). */
import type { Approval, IdName } from '../../lib/types'
import type { WardState } from './lib'

export type Flag = 'possible_cluster' | 'device_candidate' | 'watch_organism' | 'none'
export type LastImport = { status: 'complete' | 'failed'; finished_at: string | null; failed: string[] }

// ---- Ward map (P01)
export type Bed = { bed: string; state: string }
export type Ward = { id: string; code: string; name: string; beds: number; state: WardState; note: string | null; floor: number; positives_7d: number; occupied: number; beds_list: Bed[] }
export type Overview = {
  stats: { review_required: number; watch: number; routine: number; positives_7d: number; device_candidates: number }
  floors: { floor: number; wards: Ward[] }[]
  urgent: null | { id: string; ward: string; code: string; organism: string; isolate_count: number; beds: string[]; detected_at: string; first_isolate_at: string; last_isolate_at: string; waiting_minutes: number }
  last_import: LastImport
  report: null | { month: string; status: string; ready: number; total: number }
}
export type WardDetail = Pick<Ward, 'id' | 'code' | 'name' | 'beds' | 'state' | 'note' | 'floor'> & {
  cultures: { id: string; patient: string; sample_type: string | null; collected_at: string; organism: string | null; resistance_pattern: string | null }[]
  history: { as_of: string; state: WardState }[]
}

// ---- Cluster review (P02)
export type ClusterStatus = 'possible' | 'confirmed' | 'dismissed'
export type Cluster = {
  id: string; status: ClusterStatus; ward: string; ward_id: string; ward_code: string; organism: string; resistance_pattern: string | null
  isolate_count: number; first_isolate_at: string; last_isolate_at: string; window_days: number; detected_at: string; waiting_minutes: number | null
  reviewed_by: string | null; reviewed_at: string | null; review_reason: string | null
  patients: { culture_id: string; isolate_id: string; name: string; sample: string | null; collected_at: string; lab_no: string | null; bed: string | null; admitted_at: string | null; age: number | null; day_of_stay: number | null; source: string }[]
  pattern: { antibiotic: string; result: string; same: boolean }[]
  timeline: { day: string; isolates: { name: string; bed: string; sample: string | null }[]; in_window: boolean }[]
  weekly: { week: string; count: number }[]
  checks: { key: string; label: string; detail: string; source: string; ok: boolean }[]
  approval: Approval | null
  decide_as: { name: string; role: string }
}
export type Checklist = { id: string | null; ward: string; items: { key: string; done: boolean; label: string }[]; note: string | null; done_at: string | null; done_count: number; total: number }
export type ClusterMessage = {
  status: ClusterStatus; confirmed_at: string | null; confirmed_time: string; body: string
  recipients: { id: string; name: string; role: string }[]; template: string; patient_names_included: boolean
}
export type DecisionReasons = Record<'confirm' | 'dismiss', { key: string; label: string }[]>
export type NotifyResult = { sent_to: string[]; sent_at: string }

// ---- Line list (P03)
export type LineRow = {
  id: string; collected_at: string; lab_no: string | null; sample: string | null; patient: string; mrn: string | null; ward: string; ward_id: string; bed: string
  organism: string; organism_id: string; is_watchlisted: boolean; resistance_pattern: string | null; in_cluster: boolean; device_candidate: boolean; flag: Flag
}
export type LineList = {
  rows: LineRow[]; total: number; page: number; pages: number; flag_counts: Record<Flag, number>
  filters: { wards: IdName[]; organisms: IdName[]; samples: string[] }
}
export type FileExport = { file: string }

// ---- Antibiogram (P04)
export type AntibiogramCell = { antibiotic_id: string; state: 'not_tested' | 'too_few' | 'ok'; pct: number | null; n: number }
export type Antibiogram = {
  antibiotics: { id: string; code: string; name: string; drug_class: string | null }[]
  organisms: { id: string; name: string; gram: string | null; is_watchlisted: boolean; isolates: number; cells: AntibiogramCell[] }[]
  status: string; approval: Approval | null; period: string; min_tested: string
  filters: { wards: IdName[]; samples: string[] }
}

// ---- Trends (P05)
/** `pct` is null only when nothing was tested, which is always `too_few`. */
export type TrendMonth = { month: string; label: string; tested: number; resistant: number } & ({ too_few: true; pct: number | null } | { too_few: false; pct: number })
export type Trends = { organism_id: string; antibiotic_id: string; organism: string | null; antibiotic: string | null; months: TrendMonth[]; organisms: IdName[]; antibiotics: IdName[] }

// ---- Antibiotic use (P06)
export type AntibioticUse = {
  antibiotic: { id: string; name: string; ddd_grams: number }
  wards: { ward_id: string; ward: string; code: string; ddd_per_1000: number | null; baseline: number | null; state: 'above' | 'within'; history: { month: string; value: number }[] }[]
  pharmacy_late: boolean; last_import: LastImport; antibiotics: IdName[]
}

// ---- Device candidates (P07)
export type DeviceCandidate = {
  id: string; status: 'candidate' | 'meets_definition' | 'does_not_meet'
  evidence: { bed: string; items: { check: boolean; label: string; source: string }[] }
  decided_at: string | null; device_kind: string; inserted_at: string; removed_at: string | null; patient: string; mrn: string | null; ward: string | null
  sample_type: string | null; collected_at: string | null; organism: string | null; definition: string | null; definition_key: string | null; version_no: number | null
  decided_by: string | null; days_in_place: number
}
export type Devices = { items: DeviceCandidate[]; counts: { waiting: number; decided: number }; device_days: { device_kind: string; days: number }[] }

// ---- Committee report (P08)
export type ReportSection = { key: string; title: string; source: string; status: 'waiting' | 'ready' | 'approved' }
export type CommitteeReport = {
  id: string; month: string; status: 'draft' | 'final'; sections: ReportSection[]; ready: number; total: number; can_finalise: boolean
  figures: { positives: number; clusters: number; dai_confirmed: number; patient_days: number }
  by_organism: { name: string; n: number }[]; months: { month: string; status: string }[]; export_uri: string | null; finalised_at: string | null
}

// ---- Connections (P09)
export type ConnectionRun = { id: string; started_at: string; finished_at: string | null; rows_read: number | null; rows_failed: number | null; status: string; error: string | null }
export type DataConnection = {
  id: string; name: string; system_kind: string; method: string; config: Record<string, unknown>; status: string; last_exchange_at: string | null; last_error: string | null
  runs: ConnectionRun[]; feed: string; last_run: ConnectionRun | null
}
export type Connections = {
  connections: DataConnection[]; nights: { night: string; feeds: { feed: string; status: string }[]; all_ok: boolean }[]
  last_import: LastImport; fix_steps: string[]
}

// ---- Thresholds & definitions (P10)
export type Settings = {
  version: number; status: string; approved_by: string | null; pending: { version_no: number } | null
  limits: { key: string; label: string; value: string | number; unit: string | null }[]
  organisms: { id: string; name: string; gram: string | null; is_watchlisted: boolean }[]
  definitions: { id: string; key: string; version_no: number; state: string; title: string; body: string; signed_off_by: string | null; signed_off_at: string | null }[]
}
