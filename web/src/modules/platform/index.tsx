import { LayoutGrid } from 'lucide-react'
import { ModuleHero } from '../../components/ui'
import type { ModuleDef } from '../types'

function SuiteHome() {
  return <ModuleHero module="platform" icon={LayoutGrid} title="Good morning" subtitle="Everything waiting for a person, across the suite" />
}

export const module: ModuleDef = {
  key: 'platform',
  name: 'Suite home',
  tagline: 'Everything waiting for a person',
  icon: LayoutGrid,
  base: '/',
  tabs: [],
  routes: [{ index: true, element: <SuiteHome /> }],
}
