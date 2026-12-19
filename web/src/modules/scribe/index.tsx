import { Mic, Inbox } from 'lucide-react'
import { EmptyState, ModuleHero } from '../../components/ui'
import type { ModuleDef } from '../types'

function Placeholder() {
  return (
    <div className="space-y-5">
      <ModuleHero module="scribe" icon={Mic} title="Scribe" subtitle="Consultation notes from the conversation" />
      <EmptyState icon={Inbox} color="scribe" title="Being built" hint="This module's screens are on the way." />
    </div>
  )
}

export const module: ModuleDef = {
  key: 'scribe',
  name: 'Scribe',
  tagline: 'Consultation notes from the conversation',
  icon: Mic,
  base: '/scribe',
  tabs: [],
  routes: [{ index: true, element: <Placeholder /> }],
}
