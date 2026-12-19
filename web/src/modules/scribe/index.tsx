import { BarChart3, CalendarClock, FileCheck2, LayoutTemplate, Mic, Pill, Settings2 } from 'lucide-react'
import type { ModuleDef } from '../types'
import { CheckNote } from './pages/CheckNote'
import { Formulary } from './pages/Formulary'
import { Live } from './pages/Live'
import { Prescription } from './pages/Prescription'
import { Quality } from './pages/Quality'
import { Settings } from './pages/Settings'
import { Sign } from './pages/Sign'
import { Signed } from './pages/Signed'
import { Templates } from './pages/Templates'
import { Today } from './pages/Today'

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
