import { History, House, Wrench } from 'lucide-react'
import { lazyPage } from '../../lib/lazy'
import type { ModuleDef } from '../types'

const AlertInProgress = lazyPage(() => import('./pages/AlertInProgress'), 'AlertInProgress')
const Consent = lazyPage(() => import('./pages/Consent'), 'Consent')
const Contacts = lazyPage(() => import('./pages/Contacts'), 'Contacts')
const HomeToday = lazyPage(() => import('./pages/HomeToday'), 'HomeToday')
const Homes = lazyPage(() => import('./pages/Homes'), 'Homes')
const Install = lazyPage(() => import('./pages/Install'), 'Install')
const InstallPicker = lazyPage(() => import('./pages/Install'), 'InstallPicker')
const Monthly = lazyPage(() => import('./pages/Monthly'), 'Monthly')
const PastAlerts = lazyPage(() => import('./pages/PastAlerts'), 'PastAlerts')
const Routine = lazyPage(() => import('./pages/Routine'), 'Routine')
const Sensors = lazyPage(() => import('./pages/Sensors'), 'Sensors')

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
