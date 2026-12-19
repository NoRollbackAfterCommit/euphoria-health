import { PersonStanding, Inbox } from 'lucide-react'
import { EmptyState, ModuleHero } from '../../components/ui'
import type { ModuleDef } from '../types'

function Placeholder() {
  return (
    <div className="space-y-5">
      <ModuleHero module="physio" icon={PersonStanding} title="Physio" subtitle="Home exercise programmes tracked by camera" />
      <EmptyState icon={Inbox} color="physio" title="Being built" hint="This module's screens are on the way." />
    </div>
  )
}

export const module: ModuleDef = {
  key: 'physio',
  name: 'Physio',
  tagline: 'Home exercise programmes tracked by camera',
  icon: PersonStanding,
  base: '/physio',
  tabs: [],
  routes: [{ index: true, element: <Placeholder /> }],
}
