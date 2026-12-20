import { BarChart3, BookOpen, ListTodo, PersonStanding, Settings2, Users } from 'lucide-react'
import { lazyPage } from '../../lib/lazy'
import type { ModuleDef } from '../types'

const ExerciseSetup = lazyPage(() => import('./pages/ExerciseSetup'), 'ExerciseSetup')
const Library = lazyPage(() => import('./pages/Library'), 'Library')
const PatientProgress = lazyPage(() => import('./pages/PatientProgress'), 'PatientProgress')
const Patients = lazyPage(() => import('./pages/Patients'), 'Patients')
const Record = lazyPage(() => import('./pages/Record'), 'Record')
const Prescribe = lazyPage(() => import('./pages/Prescribe'), 'Prescribe')
const Results = lazyPage(() => import('./pages/Results'), 'Results')
const SessionDetail = lazyPage(() => import('./pages/SessionDetail'), 'SessionDetail')
const Settings = lazyPage(() => import('./pages/Settings'), 'Settings')
const Tasks = lazyPage(() => import('./pages/Tasks'), 'Tasks')

export const module: ModuleDef = {
  key: 'physio',
  name: 'Physio',
  tagline: 'Home exercise, measured on the phone',
  icon: PersonStanding,
  base: '/physio',
  tabs: [
    { label: 'Patients', to: '/physio', icon: Users, end: true },
    { label: 'Tasks', to: '/physio/tasks', icon: ListTodo },
    { label: 'Exercise library', to: '/physio/exercises', icon: BookOpen },
    { label: 'Clinic results', to: '/physio/results', icon: BarChart3 },
    { label: 'Clinic settings', to: '/physio/settings', icon: Settings2 },
  ],
  routes: [
    { index: true, element: <Patients /> },
    { path: 'patients/:pid', element: <PatientProgress /> },
    { path: 'patients/:pid/prescribe', element: <Prescribe /> },
    { path: 'exercises', element: <Library /> },
    { path: 'exercises/record', element: <Record /> },
    { path: 'exercises/:id', element: <ExerciseSetup /> },
    { path: 'sessions/:id', element: <SessionDetail /> },
    { path: 'tasks', element: <Tasks /> },
    { path: 'results', element: <Results /> },
    { path: 'settings', element: <Settings /> },
  ],
}
