import { BarChart3, BookOpen, ListTodo, PersonStanding, Settings2, Users } from 'lucide-react'
import type { ModuleDef } from '../types'
import { ExerciseSetup } from './pages/ExerciseSetup'
import { Library } from './pages/Library'
import { PatientProgress } from './pages/PatientProgress'
import { Patients } from './pages/Patients'
import { Prescribe } from './pages/Prescribe'
import { Results } from './pages/Results'
import { SessionDetail } from './pages/SessionDetail'
import { Settings } from './pages/Settings'
import { Tasks } from './pages/Tasks'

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
    { path: 'exercises/:id', element: <ExerciseSetup /> },
    { path: 'sessions/:id', element: <SessionDetail /> },
    { path: 'tasks', element: <Tasks /> },
    { path: 'results', element: <Results /> },
    { path: 'settings', element: <Settings /> },
  ],
}
