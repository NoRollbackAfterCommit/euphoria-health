import { ReceiptIndianRupee, Inbox } from 'lucide-react'
import { EmptyState, ModuleHero } from '../../components/ui'
import type { ModuleDef } from '../types'

function Placeholder() {
  return (
    <div className="space-y-5">
      <ModuleHero module="claims" icon={ReceiptIndianRupee} title="Claims" subtitle="Insurance claim files, ready first time" />
      <EmptyState icon={Inbox} color="claims" title="Being built" hint="This module's screens are on the way." />
    </div>
  )
}

export const module: ModuleDef = {
  key: 'claims',
  name: 'Claims',
  tagline: 'Insurance claim files, ready first time',
  icon: ReceiptIndianRupee,
  base: '/claims',
  tabs: [],
  routes: [{ index: true, element: <Placeholder /> }],
}
