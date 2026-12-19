import { BarChart3, CalendarClock, FileCheck2, LayoutTemplate, Mic, Pill, Settings2 } from 'lucide-react'
import { lazyPage } from '../../lib/lazy'
import type { ModuleDef } from '../types'

const CheckNote = lazyPage(() => import('./pages/CheckNote'), 'CheckNote')
const Formulary = lazyPage(() => import('./pages/Formulary'), 'Formulary')
const Live = lazyPage(() => import('./pages/Live'), 'Live')
const Prescription = lazyPage(() => import('./pages/Prescription'), 'Prescription')
const Quality = lazyPage(() => import('./pages/Quality'), 'Quality')
const Settings = lazyPage(() => import('./pages/Settings'), 'Settings')
const Sign = lazyPage(() => import('./pages/Sign'), 'Sign')
const Signed = lazyPage(() => import('./pages/Signed'), 'Signed')
const Templates = lazyPage(() => import('./pages/Templates'), 'Templates')
const Today = lazyPage(() => import('./pages/Today'), 'Today')

export const module: ModuleDef = {
  key: 'scribe',
  name: 'Scribe',
  tagline: 'Consultation notes from the conversation',
  icon: Mic,
  base: '/scribe',
  tabs: [
    { label: 'Today', to: '/scribe', icon: CalendarClock, end: true },
    { label: 'Signed notes', to: '/scribe/signed', icon: FileCheck2 },
    { label: 'Templates', to: '/scribe/templates', icon: LayoutTemplate },
    { label: 'Formulary', to: '/scribe/formulary', icon: Pill },
    { label: 'Quality', to: '/scribe/quality', icon: BarChart3 },
    { label: 'Settings', to: '/scribe/settings', icon: Settings2 },
  ],
  routes: [
    { index: true, element: <Today /> },
    { path: 'live/:id', element: <Live /> },
    { path: 'note/:id', element: <CheckNote /> },
    { path: 'note/:id/prescription', element: <Prescription /> },
    { path: 'note/:id/sign', element: <Sign /> },
    { path: 'signed', element: <Signed /> },
    { path: 'templates', element: <Templates /> },
    { path: 'formulary', element: <Formulary /> },
    { path: 'quality', element: <Quality /> },
    { path: 'settings', element: <Settings /> },
  ],
}
