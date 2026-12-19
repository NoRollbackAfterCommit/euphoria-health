import { Activity as ActivityIcon, FlaskConical, History as HistoryIcon, ListChecks, PauseCircle, Send, Settings as SettingsIcon, TestTubes } from 'lucide-react'
import type { ModuleDef } from '../types'
import { Activity } from './pages/Activity'
import { Catalogue } from './pages/Catalogue'
import { CheckValues } from './pages/CheckValues'
import { Delivery } from './pages/Delivery'
import { ExplanationPreview } from './pages/ExplanationPreview'
import { History } from './pages/History'
import { Holds } from './pages/Holds'
import { Queue } from './pages/Queue'
import { Settings } from './pages/Settings'
import { Wording } from './pages/Wording'

export const module: ModuleDef = {
  key: 'reports',
  name: 'Lab Reports',
  tagline: 'Lab results explained to patients',
  icon: FlaskConical,
  base: '/reports',
  tabs: [
    { label: 'Queue', to: '/reports', icon: ListChecks, end: true },
    { label: 'On hold', to: '/reports/holds', icon: PauseCircle },
    { label: 'History', to: '/reports/history', icon: HistoryIcon },
    { label: 'Tests', to: '/reports/tests', icon: TestTubes },
    { label: 'Delivery', to: '/reports/delivery', icon: Send },
    { label: 'Activity', to: '/reports/activity', icon: ActivityIcon },
    { label: 'Settings', to: '/reports/settings', icon: SettingsIcon },
  ],
  routes: [
    { index: true, element: <Queue /> },
    { path: 'holds', element: <Holds /> },
    { path: 'history', element: <History /> },
    { path: 'history/:patientId', element: <History /> },
    { path: 'tests', element: <Catalogue /> },
    { path: 'tests/:id/wording', element: <Wording /> },
    { path: 'delivery', element: <Delivery /> },
    { path: 'activity', element: <Activity /> },
    { path: 'settings', element: <Settings /> },
    { path: ':id/check', element: <CheckValues /> },
    { path: ':id/explanation', element: <ExplanationPreview /> },
  ],
}
