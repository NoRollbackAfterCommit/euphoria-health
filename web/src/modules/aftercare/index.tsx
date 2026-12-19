import { BarChart3, CalendarCheck, HeartHandshake, Inbox, PhoneCall, ScrollText, Settings2, UserPlus } from 'lucide-react'
import type { ModuleDef } from '../types'
import { EditQuestion } from './pages/EditQuestion'
import { Enrol } from './pages/Enrol'
import { FollowUps } from './pages/FollowUps'
import { Queue } from './pages/Queue'
import { Record } from './pages/Record'
import { RedFlagTask } from './pages/RedFlagTask'
import { Results } from './pages/Results'
import { Scripts } from './pages/Scripts'
import { Settings } from './pages/Settings'
import { TodaysCalls } from './pages/TodaysCalls'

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
