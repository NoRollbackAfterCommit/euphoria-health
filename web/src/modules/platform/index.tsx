import { BookOpen, Cpu, History, Inbox, LayoutGrid, Palette, Plug, ScrollText, ShieldCheck, Users as UsersIcon } from 'lucide-react'
import { lazyPage } from '../../lib/lazy'
import type { ModuleDef } from '../types'

const Audit = lazyPage(() => import('./pages/Audit'), 'Audit')
const Connections = lazyPage(() => import('./pages/Connections'), 'Connections')
const Consent = lazyPage(() => import('./pages/Consent'), 'Consent')
const Foundations = lazyPage(() => import('./pages/Foundations'), 'Foundations')
const Library = lazyPage(() => import('./pages/Library'), 'Library')
const LibraryBrowse = lazyPage(() => import('./pages/LibraryBrowse'), 'LibraryBrowse')
const LibraryReleases = lazyPage(() => import('./pages/LibraryReleases'), 'LibraryReleases')
const LibraryUpdates = lazyPage(() => import('./pages/LibraryUpdates'), 'LibraryUpdates')
const LocalAI = lazyPage(() => import('./pages/LocalAI'), 'LocalAI')
const MyTasks = lazyPage(() => import('./pages/MyTasks'), 'MyTasks')
const Rules = lazyPage(() => import('./pages/Rules'), 'Rules')
const SuiteHome = lazyPage(() => import('./pages/SuiteHome'), 'SuiteHome')
const Users = lazyPage(() => import('./pages/Users'), 'Users')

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
    { label: 'Library', to: '/admin/library', icon: BookOpen },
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
    { path: 'admin/library', element: <Library /> },
    { path: 'admin/library/browse', element: <LibraryBrowse /> },
    { path: 'admin/library/releases', element: <LibraryReleases /> },
    { path: 'admin/library/releases/:id', element: <LibraryReleases /> },
    { path: 'admin/library/updates', element: <LibraryUpdates /> },
    { path: 'foundations', element: <Foundations /> },
  ],
}
