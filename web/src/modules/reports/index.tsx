import { Activity as ActivityIcon, FlaskConical, History as HistoryIcon, ListChecks, PauseCircle, Send, Settings as SettingsIcon, TestTubes } from 'lucide-react'
import { lazyPage } from '../../lib/lazy'
import type { ModuleDef } from '../types'

const Activity = lazyPage(() => import('./pages/Activity'), 'Activity')
const Catalogue = lazyPage(() => import('./pages/Catalogue'), 'Catalogue')
const CheckValues = lazyPage(() => import('./pages/CheckValues'), 'CheckValues')
const Delivery = lazyPage(() => import('./pages/Delivery'), 'Delivery')
const ExplanationPreview = lazyPage(() => import('./pages/ExplanationPreview'), 'ExplanationPreview')
const History = lazyPage(() => import('./pages/History'), 'History')
const Holds = lazyPage(() => import('./pages/Holds'), 'Holds')
const Queue = lazyPage(() => import('./pages/Queue'), 'Queue')
const Settings = lazyPage(() => import('./pages/Settings'), 'Settings')
const Wording = lazyPage(() => import('./pages/Wording'), 'Wording')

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
