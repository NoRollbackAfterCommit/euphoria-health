import { Bug, Inbox } from 'lucide-react'
import { EmptyState, ModuleHero } from '../../components/ui'
import type { ModuleDef } from '../types'

function Placeholder() {
  return (
    <div className="space-y-5">
      <ModuleHero module="infection" icon={Bug} title="Infection Watch" subtitle="Clusters, resistance and antibiotic use" />
      <EmptyState icon={Inbox} color="infection" title="Being built" hint="This module's screens are on the way." />
    </div>
  )
}

export const module: ModuleDef = {
  key: 'infection',
  name: 'Infection Watch',
  tagline: 'Clusters, resistance and antibiotic use',
  icon: Bug,
  base: '/infection',
  tabs: [],
  routes: [{ index: true, element: <Placeholder /> }],
}
