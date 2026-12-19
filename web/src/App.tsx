import { Navigate, Outlet, createBrowserRouter, RouterProvider, type RouteObject } from 'react-router-dom'
import { Loading } from './components/ui'
import { useAuth } from './lib/auth'
import { tokenStore } from './lib/api'
import { MODULES } from './modules/registry'
import { AppShell } from './shell/AppShell'
import { SignIn } from './shell/SignIn'

function RequireAuth() {
  const { me, loading } = useAuth()
  if (!tokenStore.get()) return <Navigate to="/sign-in" replace />
  if (loading || !me) return <Loading label="Signing you in" />
  return <Outlet />
}

const moduleRoutes: RouteObject[] = MODULES.map((m) =>
  m.base === '/' ? { path: '/', children: m.routes } : { path: m.base, children: m.routes },
)

const router = createBrowserRouter([
  { path: '/sign-in', element: <SignIn /> },
  { element: <RequireAuth />, children: [{ element: <AppShell />, children: moduleRoutes }] },
  { path: '*', element: <Navigate to="/" replace /> },
])

export default function App() {
  return <RouterProvider router={router} />
}
