import { FlaskConical, Inbox } from 'lucide-react'
import { EmptyState, ModuleHero } from '../../components/ui'
import type { ModuleDef } from '../types'

function Placeholder() {
  return (
    <div className="space-y-5">
      <ModuleHero module="reports" icon={FlaskConical} title="Lab Reports" subtitle="Lab results explained to patients" />
      <EmptyState icon={Inbox} color="reports" title="Being built" hint="This module's screens are on the way." />
    </div>
  )
}

export const module: ModuleDef = {
  key: 'reports',
  name: 'Lab Reports',
  tagline: 'Lab results explained to patients',
  icon: FlaskConical,
  base: '/reports',
  tabs: [],
  routes: [{ index: true, element: <Placeholder /> }],
}
