import {
  Activity, AlertOctagon, Bath, BatteryLow, BedDouble, BellRing, CalendarRange, CheckCircle2, CookingPot, DoorClosed, DoorOpen, FileCheck2,
  GraduationCap, HelpCircle, House, MessageSquare, PauseCircle, Phone, PhoneCall, Radar, Siren, Smartphone, Sofa, Speaker,
  SlidersHorizontal, Users, Wifi, WifiOff, Wrench, XCircle, type LucideIcon,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { api } from '../../lib/api'
import { Avatar, BackLink, Button, Card, clsx, type Status, MetaChip } from '../../components/ui'
import type { Home, HomeList, HomeState } from './types'

export const homeStateMeta: Record<HomeState, { label: string; status: Status; icon: LucideIcon; hex: string; tint: string }> = {
  alert: { label: 'Alert', status: 'critical', icon: Siren, hex: '#D92D20', tint: '#FBEFEF' },
  check_in: { label: 'Check in', status: 'watch', icon: PhoneCall, hex: '#D48806', tint: '#FBF4EA' },
  offline: { label: 'Home offline', status: 'neutral', icon: WifiOff, hex: '#64748B', tint: '#EEF1F6' },
  paused: { label: 'Paused', status: 'info', icon: PauseCircle, hex: '#7A5AC8', tint: '#F3F0FA' },
  learning: { label: 'Learning routine', status: 'info', icon: GraduationCap, hex: '#3A7CC0', tint: '#EEF4FA' },
  all_well: { label: 'All well', status: 'good', icon: CheckCircle2, hex: '#17A05D', tint: '#EEF6F0' },
  installing: { label: 'Installing', status: 'neutral', icon: Wrench, hex: '#5B6BD6', tint: '#ECEBFF' },
}
export const stateMeta = (s: string) => homeStateMeta[s as HomeState] ?? homeStateMeta.all_well
export function HomeStateChip({ state }: { state: string }) {
  const m = stateMeta(state)
  return <MetaChip m={m} />
}

const roomMeta: Record<string, { icon: LucideIcon; hex: string; tint: string }> = {
  bedroom: { icon: BedDouble, hex: '#7A5AC8', tint: '#F3EEFF' },
  bathroom: { icon: Bath, hex: '#3A7CC0', tint: '#E6F6FE' },
  kitchen: { icon: CookingPot, hex: '#D48806', tint: '#FFF6E3' },
  living: { icon: Sofa, hex: '#17A05D', tint: '#E8FAEE' },
  entrance: { icon: DoorOpen, hex: '#B5527A', tint: '#FDECF5' },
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
  ok: { label: 'Working', status: 'good', icon: Wifi, hex: '#17A05D' },
  low_battery: { label: 'Low battery', status: 'watch', icon: BatteryLow, hex: '#D48806' },
  offline: { label: 'Offline', status: 'critical', icon: WifiOff, hex: '#D92D20' },
}
export const sensorStatus = (s: string) => sensorStatusMeta[s] ?? sensorStatusMeta.ok

const kindMeta: Record<string, { label: string; icon: LucideIcon; hex: string }> = {
  possible_fall: { label: 'Possible fall', icon: AlertOctagon, hex: '#D92D20' },
  inactivity: { label: 'No movement', icon: Activity, hex: '#D48806' },
  missed_routine: { label: 'Missed routine', icon: CalendarRange, hex: '#D48806' },
  help_request: { label: 'Help button', icon: BellRing, hex: '#D92D20' },
  device_offline: { label: 'Home offline', icon: WifiOff, hex: '#64748B' },
}
export const alertKind = (k: string) => kindMeta[k] ?? { label: k, icon: Siren, hex: '#D92D20' }

export const verdictMeta: Record<string, { label: string; status: Status; icon: LucideIcon; hex: string }> = {
  real: { label: 'Real', status: 'critical', icon: Siren, hex: '#D92D20' },
  false: { label: 'False alarm', status: 'good', icon: XCircle, hex: '#17A05D' },
  unknown: { label: 'Could not confirm', status: 'watch', icon: HelpCircle, hex: '#D48806' },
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

/** Query for the homes list (shared by the homes board and the install picker). */
export const homesQuery = {
  queryKey: ['eldercare', 'homes'],
  queryFn: () => api<HomeList>('/eldercare/homes'),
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
        <div className="h-0.5" style={{ background: m.hex }} />
        <div className="flex flex-wrap items-center gap-4 p-5">
          <Avatar name={home.resident} size={44} />
          <div className="min-w-0 flex-1">
            <h1 className="text-[21px] leading-7">{home.resident}</h1>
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
    <div className="flex items-center gap-2.5 rounded-lg border border-[#BAE6FD] bg-[#F5F8FC] px-4 py-2.5 text-[13.5px] text-[#075985]">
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
