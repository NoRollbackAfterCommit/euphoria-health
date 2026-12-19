import { Bug, FileText, Grid3x3, List, Map, Pill, PlugZap, SlidersHorizontal, Syringe, TrendingUp } from 'lucide-react'
import type { ModuleDef } from '../types'
import { Antibiogram } from './pages/Antibiogram'
import { AntibioticUse } from './pages/AntibioticUse'
import { ClusterReview } from './pages/ClusterReview'
import { CommitteeReport } from './pages/CommitteeReport'
import { Connections } from './pages/Connections'
import { Devices } from './pages/Devices'
import { LineList } from './pages/LineList'
import { Thresholds } from './pages/Thresholds'
import { Trends } from './pages/Trends'
import { WardMap } from './pages/WardMap'


export const module: ModuleDef = {
  key: 'infection',
  name: 'Infection Watch',
  tagline: 'Clusters, resistance and antibiotic use',
  icon: Bug,
  base: '/infection',
  tabs: [
    { label: 'Ward map', to: '/infection', icon: Map, end: true },
    { label: 'Line list', to: '/infection/line-list', icon: List },
    { label: 'Antibiogram', to: '/infection/antibiogram', icon: Grid3x3 },
    { label: 'Trends', to: '/infection/trends', icon: TrendingUp },
    { label: 'Antibiotic use', to: '/infection/use', icon: Pill },
    { label: 'Devices', to: '/infection/devices', icon: Syringe },
    { label: 'Committee report', to: '/infection/report', icon: FileText },
    { label: 'Connections', to: '/infection/connections', icon: PlugZap },
    { label: 'Thresholds', to: '/infection/thresholds', icon: SlidersHorizontal },
  ],
  routes: [
    { index: true, element: <WardMap /> },
    { path: 'cluster/:id', element: <ClusterReview /> },
    { path: 'line-list', element: <LineList /> },
    { path: 'antibiogram', element: <Antibiogram /> },
    { path: 'trends', element: <Trends /> },
    { path: 'use', element: <AntibioticUse /> },
    { path: 'devices', element: <Devices /> },
    { path: 'report', element: <CommitteeReport /> },
    { path: 'connections', element: <Connections /> },
    { path: 'thresholds', element: <Thresholds /> },
  ],
}
