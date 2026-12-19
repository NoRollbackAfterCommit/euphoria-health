import { History, House, Wrench } from 'lucide-react'
import type { ModuleDef } from '../types'
import { AlertInProgress } from './pages/AlertInProgress'
import { Consent } from './pages/Consent'
import { Contacts } from './pages/Contacts'
import { HomeToday } from './pages/HomeToday'
import { Homes } from './pages/Homes'
import { Install, InstallPicker } from './pages/Install'
import { Monthly } from './pages/Monthly'
import { PastAlerts } from './pages/PastAlerts'
import { Routine } from './pages/Routine'
import { Sensors } from './pages/Sensors'

export const module: ModuleDef = {
  key: 'eldercare',
  name: 'Elder Care',
  tagline: 'Safe-at-home monitoring for older people',
  icon: House,
  base: '/eldercare',
  tabs: [
    { label: 'Homes', to: '/eldercare', icon: House, end: true },
    { label: 'Review past alerts', to: '/eldercare/alerts', icon: History, end: true },
    { label: 'Install a home', to: '/eldercare/install', icon: Wrench },
  ],
  routes: [
    { index: true, element: <Homes /> },
    { path: 'alerts', element: <PastAlerts /> },
    { path: 'alerts/:aid', element: <AlertInProgress /> },
    { path: 'install', element: <InstallPicker /> },
    { path: 'homes/:hid', element: <HomeToday /> },
    { path: 'homes/:hid/install', element: <Install /> },
    { path: 'homes/:hid/sensors', element: <Sensors /> },
    { path: 'homes/:hid/routine', element: <Routine /> },
    { path: 'homes/:hid/contacts', element: <Contacts /> },
    { path: 'homes/:hid/monthly', element: <Monthly /> },
    { path: 'homes/:hid/consent', element: <Consent /> },
  ],
}
