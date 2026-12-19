import { HeartHandshake, Inbox } from 'lucide-react'
import { EmptyState, ModuleHero } from '../../components/ui'
import type { ModuleDef } from '../types'

function Placeholder() {
  return (
    <div className="space-y-5">
      <ModuleHero module="aftercare" icon={HeartHandshake} title="Aftercare" subtitle="Calls after discharge, red flags first" />
      <EmptyState icon={Inbox} color="aftercare" title="Being built" hint="This module's screens are on the way." />
    </div>
  )
}

export const module: ModuleDef = {
  key: 'aftercare',
  name: 'Aftercare',
  tagline: 'Calls after discharge, red flags first',
  icon: HeartHandshake,
  base: '/aftercare',
  tabs: [],
  routes: [{ index: true, element: <Placeholder /> }],
}
