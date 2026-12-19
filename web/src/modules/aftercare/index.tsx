import { BarChart3, CalendarCheck, HeartHandshake, Inbox, PhoneCall, ScrollText, Settings2, UserPlus } from 'lucide-react'
import { lazyPage } from '../../lib/lazy'
import type { ModuleDef } from '../types'

const EditQuestion = lazyPage(() => import('./pages/EditQuestion'), 'EditQuestion')
const Enrol = lazyPage(() => import('./pages/Enrol'), 'Enrol')
const FollowUps = lazyPage(() => import('./pages/FollowUps'), 'FollowUps')
const Queue = lazyPage(() => import('./pages/Queue'), 'Queue')
const Record = lazyPage(() => import('./pages/Record'), 'Record')
const RedFlagTask = lazyPage(() => import('./pages/RedFlagTask'), 'RedFlagTask')
const Results = lazyPage(() => import('./pages/Results'), 'Results')
const Scripts = lazyPage(() => import('./pages/Scripts'), 'Scripts')
const Settings = lazyPage(() => import('./pages/Settings'), 'Settings')
const TodaysCalls = lazyPage(() => import('./pages/TodaysCalls'), 'TodaysCalls')

export const module: ModuleDef = {
  key: 'aftercare',
  name: 'Aftercare',
  tagline: 'Calls after discharge, red flags first',
  icon: HeartHandshake,
  base: '/aftercare',
  tabs: [
    { label: 'Queue', to: '/aftercare', icon: Inbox, end: true },
    { label: "Today's calls", to: '/aftercare/calls', icon: PhoneCall },
    { label: 'Enrol', to: '/aftercare/enrol', icon: UserPlus },
    { label: 'Follow-ups', to: '/aftercare/follow-ups', icon: CalendarCheck },
    { label: 'Scripts', to: '/aftercare/scripts', icon: ScrollText },
    { label: 'Results', to: '/aftercare/results', icon: BarChart3 },
    { label: 'Settings', to: '/aftercare/settings', icon: Settings2 },
  ],
  routes: [
    { index: true, element: <Queue /> },
    { path: 'task/:id', element: <RedFlagTask /> },
    { path: 'enrol', element: <Enrol /> },
    { path: 'calls', element: <TodaysCalls /> },
    { path: 'patient/:id', element: <Record /> },
    { path: 'scripts', element: <Scripts /> },
    { path: 'questions/:id', element: <EditQuestion /> },
    { path: 'follow-ups', element: <FollowUps /> },
    { path: 'results', element: <Results /> },
    { path: 'settings', element: <Settings /> },
  ],
}
