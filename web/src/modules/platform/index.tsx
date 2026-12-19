import { Cpu, History, Inbox, LayoutGrid, Palette, Plug, ScrollText, ShieldCheck, Users as UsersIcon } from 'lucide-react'
import type { ModuleDef } from '../types'
import { Audit } from './pages/Audit'
import { Connections } from './pages/Connections'
import { Consent } from './pages/Consent'
import { Foundations } from './pages/Foundations'
import { LocalAI } from './pages/LocalAI'
import { MyTasks } from './pages/MyTasks'
import { Rules } from './pages/Rules'
import { SuiteHome } from './pages/SuiteHome'
import { Users } from './pages/Users'

export const module: ModuleDef = {
  key: 'platform',
  name: 'Suite home',
  tagline: 'Everything waiting for a person',
  icon: LayoutGrid,
  base: '/',
  tabs: [
    { label: 'Home', to: '/', icon: LayoutGrid, end: true },
    { label: 'My tasks', to: '/tasks', icon: Inbox },
    { label: 'Users', to: '/admin/users', icon: UsersIcon },
    { label: 'Rules', to: '/admin/rules', icon: ScrollText },
    { label: 'Audit', to: '/admin/audit', icon: History },
    { label: 'Local AI', to: '/admin/ai', icon: Cpu },
    { label: 'Privacy', to: '/admin/consent', icon: ShieldCheck },
    { label: 'Connections', to: '/admin/connections', icon: Plug },
    { label: 'Foundations', to: '/foundations', icon: Palette },
  ],
  routes: [
    { index: true, element: <SuiteHome /> },
    { path: 'tasks', element: <MyTasks /> },
    { path: 'admin/users', element: <Users /> },
    { path: 'admin/rules', element: <Rules /> },
    { path: 'admin/audit', element: <Audit /> },
    { path: 'admin/ai', element: <LocalAI /> },
    { path: 'admin/consent', element: <Consent /> },
    { path: 'admin/connections', element: <Connections /> },
    { path: 'foundations', element: <Foundations /> },
  ],
}
