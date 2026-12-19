import {
  Activity, AlertOctagon, Bath, BatteryLow, BedDouble, BellRing, CalendarRange, CheckCircle2, CookingPot, DoorClosed, DoorOpen, FileCheck2,
  GraduationCap, HelpCircle, House, MessageSquare, PauseCircle, Phone, PhoneCall, Radar, Siren, Smartphone, Sofa, Speaker,
  SlidersHorizontal, Users, Wifi, WifiOff, Wrench, XCircle, type LucideIcon,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { api } from '../../lib/api'
import { Avatar, BackLink, Button, Card, clsx, type Status, MetaChip } from '../../components/ui'

export type HomeState = 'alert' | 'check_in' | 'offline' | 'paused' | 'learning' | 'all_well' | 'installing'
export const homeStateMeta: Record<HomeState, { label: string; status: Status; icon: LucideIcon; hex: string; tint: string }> = {
  alert: { label: 'Alert', status: 'critical', icon: Siren, hex: '#F43F5E', tint: '#FFE6EA' },
  check_in: { label: 'Check in', status: 'watch', icon: PhoneCall, hex: '#F59E0B', tint: '#FFF4DC' },
  offline: { label: 'Home offline', status: 'neutral', icon: WifiOff, hex: '#64748B', tint: '#EEF1F6' },
  paused: { label: 'Paused', status: 'info', icon: PauseCircle, hex: '#8B5CF6', tint: '#F1ECFF' },
  learning: { label: 'Learning routine', status: 'info', icon: GraduationCap, hex: '#0EA5E9', tint: '#E0F4FE' },
  all_well: { label: 'All well', status: 'good', icon: CheckCircle2, hex: '#22C55E', tint: '#E3F9EA' },
  installing: { label: 'Installing', status: 'neutral', icon: Wrench, hex: '#6366F1', tint: '#ECEBFF' },
}
export const stateMeta = (s: string) => homeStateMeta[s as HomeState] ?? homeStateMeta.all_well
export function HomeStateChip({ state }: { state: string }) {
  const m = stateMeta(state)
  return <MetaChip m={m} />
}

const roomMeta: Record<string, { icon: LucideIcon; hex: string; tint: string }> = {
  bedroom: { icon: BedDouble, hex: '#8B5CF6', tint: '#F3EEFF' },
  bathroom: { icon: Bath, hex: '#0EA5E9', tint: '#E6F6FE' },
  kitchen: { icon: CookingPot, hex: '#F59E0B', tint: '#FFF6E3' },
  living: { icon: Sofa, hex: '#22C55E', tint: '#E8FAEE' },
  entrance: { icon: DoorOpen, hex: '#EC4899', tint: '#FDECF5' },
}
export const room = (k: string) => roomMeta[k] ?? { icon: House, hex: '#64748B', tint: '#EEF1F6' }

const sensorMeta: Record<string, { label: string; icon: LucideIcon }> = {
  motion: { label: 'Motion', icon: Activity },
  door: { label: 'Door', icon: DoorClosed },
  speaker: { label: 'Speaker', icon: Speaker },
  help_button: { label: 'Help button', icon: BellRing },
  radar_fall: { label: 'Fall radar', icon: Radar },
}
export const sensor = (k: string) => sensorMeta[k] ?? { label: k, icon: Activity }

const sensorStatusMeta: Record<string, { label: string; status: Status; icon: LucideIcon; hex: string }> = {
  ok: { label: 'Working', status: 'good', icon: Wifi, hex: '#22C55E' },
  low_battery: { label: 'Low battery', status: 'watch', icon: BatteryLow, hex: '#F59E0B' },
  offline: { label: 'Offline', status: 'critical', icon: WifiOff, hex: '#F43F5E' },
}
export const sensorStatus = (s: string) => sensorStatusMeta[s] ?? sensorStatusMeta.ok

const kindMeta: Record<string, { label: string; icon: LucideIcon; hex: string }> = {
  possible_fall: { label: 'Possible fall', icon: AlertOctagon, hex: '#F43F5E' },
  inactivity: { label: 'No movement', icon: Activity, hex: '#F59E0B' },
  missed_routine: { label: 'Missed routine', icon: CalendarRange, hex: '#F59E0B' },
  help_request: { label: 'Help button', icon: BellRing, hex: '#F43F5E' },
  device_offline: { label: 'Home offline', icon: WifiOff, hex: '#64748B' },
}
export const alertKind = (k: string) => kindMeta[k] ?? { label: k, icon: Siren, hex: '#F43F5E' }

export const verdictMeta: Record<string, { label: string; status: Status; icon: LucideIcon; hex: string }> = {
  real: { label: 'Real', status: 'critical', icon: Siren, hex: '#F43F5E' },
  false: { label: 'False alarm', status: 'good', icon: XCircle, hex: '#22C55E' },
  unknown: { label: 'Could not confirm', status: 'watch', icon: HelpCircle, hex: '#F59E0B' },
  unmarked: { label: 'Not marked', status: 'neutral', icon: HelpCircle, hex: '#94A3B8' },
}

export const voiceMeta: Record<string, { label: string; status: Status }> = {
  no_reply: { label: 'No reply', status: 'critical' },
  replied_ok: { label: 'Said they are fine', status: 'good' },
  asked_for_help: { label: 'Asked for help', status: 'critical' },
  not_done: { label: 'Not tried', status: 'neutral' },
}

export const responseMeta: Record<string, { label: string; status: Status }> = {
  no_response: { label: 'No answer', status: 'critical' },
  acknowledged: { label: 'Saw it', status: 'good' },
  going: { label: 'Going now', status: 'good' },
  passed_on: { label: 'Passed on', status: 'watch' },
}

export const reachIcon: Record<string, LucideIcon> = { app: Smartphone, call: Phone, sms: MessageSquare }

/** One home as `/eldercare/homes` lists it. */
export type Home = {
  id: string; status: string; state: HomeState; resident: string; age: number | null; sex: string | null; phone: string | null
  address_line: string; city: string | null; installed_at: string | null; baseline_ready_at: string | null; patient_id: string
  open_alert: { id: string; kind: string; raised_at: string } | null; open_alerts: number
  last_activity: { at: string; room: string | null } | null; sensors: { total: number; low: number; offline: number }
  pause: { ends_at: string | null; paused_by: string } | null; learning_day: number | null
}

/** Query for the homes list (shared by the homes board and the install picker). */
export const homesQuery = {
  queryKey: ['eldercare', 'homes'],
  queryFn: () => api<{ items: Home[]; counts: Record<HomeState, number>; notice: string }>('/eldercare/homes'),
}

export const hhmm = (t?: string | null) => (t ? t.slice(0, 5) : '[TIME]')

/** Header shown on every page about one home, with the per-home sub navigation. */
export function HomeHeader({ home, back = { to: '/eldercare', label: 'homes' }, actions }: { home: Pick<Home, 'id' | 'state' | 'resident' | 'age' | 'address_line' | 'phone'>; back?: { to: string; label: string }; actions?: React.ReactNode }) {
  const m = stateMeta(home.state)
  const links = [
    { to: `/eldercare/homes/${home.id}`, label: 'Today', icon: House, end: true },
    { to: `/eldercare/homes/${home.id}/sensors`, label: 'Sensors', icon: Radar },
    { to: `/eldercare/homes/${home.id}/routine`, label: 'Routine', icon: SlidersHorizontal },
    { to: `/eldercare/homes/${home.id}/contacts`, label: 'People to alert', icon: Users },
    { to: `/eldercare/homes/${home.id}/monthly`, label: 'Monthly', icon: CalendarRange },
    { to: `/eldercare/homes/${home.id}/consent`, label: 'Consent', icon: FileCheck2 },
  ]
  return (
    <div>
      <BackLink to={back.to} label={back.label} />
      <Card className="overflow-hidden">
        <div className="h-1.5" style={{ background: `linear-gradient(90deg, ${m.hex}, #0EA5E9, #6366F1)` }} />
        <div className="flex flex-wrap items-center gap-4 p-5">
          <Avatar name={home.resident} size={56} />
          <div className="min-w-0 flex-1">
            <h1 className="text-[26px] leading-8">{home.resident}</h1>
            <div className="text-[14px] text-text2">{home.age ? `${home.age} y · ` : ''}{home.address_line}</div>
          </div>
          <HomeStateChip state={home.state} />
          {actions}
          {home.phone && <a href={`tel:${home.phone}`}><Button variant="secondary" icon={Phone}>Call {home.resident.split(' ')[0]}</Button></a>}
        </div>
        <nav className="flex gap-1 overflow-x-auto border-t border-line px-3">
          {links.map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end}
              className={({ isActive }) => clsx('inline-flex shrink-0 items-center gap-1.5 border-b-[3px] px-3 py-2.5 text-[14px] font-semibold', isActive ? 'border-eldercare-500 text-eldercare-700' : 'border-transparent text-text2 hover:text-midnight')}>
              <l.icon className="size-4" />{l.label}
            </NavLink>
          ))}
        </nav>
      </Card>
    </div>
  )
}

export function Notice({ text }: { text: string }) {
  return (
    <div className="flex items-center gap-2.5 rounded-2xl border border-[#BAE6FD] bg-[#F0F9FF] px-4 py-2.5 text-[13.5px] text-[#075985]">
      <Siren className="size-4 shrink-0" />{text}
    </div>
  )
}

export function roomKind(name: string) {
  const n = name.toLowerCase()
  if (n.includes('bath') || n.includes('toilet')) return 'bathroom'
  if (n.includes('kitchen')) return 'kitchen'
  if (n.includes('bed')) return 'bedroom'
  if (n.includes('door') || n.includes('entr') || n.includes('hall')) return 'entrance'
  return 'living'
}
