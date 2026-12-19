import { House, Inbox } from 'lucide-react'
import { EmptyState, ModuleHero } from '../../components/ui'
import type { ModuleDef } from '../types'

function Placeholder() {
  return (
    <div className="space-y-5">
      <ModuleHero module="eldercare" icon={House} title="Elder Care" subtitle="Safe-at-home monitoring for older people" />
      <EmptyState icon={Inbox} color="eldercare" title="Being built" hint="This module's screens are on the way." />
    </div>
  )
}

export const module: ModuleDef = {
  key: 'eldercare',
  name: 'Elder Care',
  tagline: 'Safe-at-home monitoring for older people',
  icon: House,
  base: '/eldercare',
  tabs: [],
  routes: [{ index: true, element: <Placeholder /> }],
}
