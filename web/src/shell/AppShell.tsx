import { Bell, ChevronRight, ChevronsLeft, ChevronsRight, LogOut, Search } from 'lucide-react'
import { Suspense, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { Avatar, clsx, IconButton, Loading, SampleDataChip } from '../components/ui'
import { accessModuleForPath, useAuth } from '../lib/auth'
import { useDeployment } from '../lib/deployment'
import { MODULES } from '../modules/registry'
import { DictionaryButton } from '../modules/platform/library/Dictionary'
import { moduleTheme } from '../modules/theme'
import type { ModuleDef } from '../modules/types'
import { NoAccess } from './NoAccess'

function currentModule(pathname: string): ModuleDef {
  return MODULES.filter((m) => m.base !== '/').find((m) => pathname === m.base || pathname.startsWith(m.base + '/')) ?? MODULES[0]
}

export function AppShell() {
  const { me, signOut, can } = useAuth()
  const { pathname } = useLocation()
  const [collapsed, setCollapsed] = useState(false)
  const deployment = useDeployment()
  const mod = currentModule(pathname)
  // Rail and tabs show only what the user's roles allow; direct links to anything else show "No access".
  const allowed = (path: string, key: string) => { const m = accessModuleForPath(path, key); return m === null || can(m) }
  const railModules = MODULES.filter((m) => allowed(m.base, m.key))
  const tabs = mod.tabs.filter((tab) => allowed(tab.to, mod.key))
  const blocked = !allowed(pathname, mod.key)
  const role = me?.roles[0]?.replace(/_/g, ' ')

  return (
    <div className="flex h-full">
      {/* Navigation */}
      <aside className={clsx('flex shrink-0 flex-col border-r border-line bg-white transition-[width] duration-150', collapsed ? 'w-[68px]' : 'w-[232px]')}>
        <div className={clsx('flex h-14 items-center gap-2.5 border-b border-line', collapsed ? 'justify-center px-2' : 'px-4')}>
          <img src="/favicon.svg" className="size-7" alt="" />
          {!collapsed && (
            <div className="min-w-0 leading-tight">
              <div className="text-[14px] font-semibold tracking-[-0.01em]">Euphoria Health</div>
              <div className="truncate text-[12px] text-text3">{me?.organisation.name ?? 'Meghna Hospital'}</div>
            </div>
          )}
        </div>
        <nav aria-label="Modules" className="flex-1 overflow-y-auto px-2.5 py-3">
          {!collapsed && <div className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-[0.06em] text-[#8a94a6]">Modules</div>}
          <div className="space-y-0.5">
            {railModules.map((m) => {
              const mt = moduleTheme[m.key]
              const active = m.key === mod.key
              return (
                <NavLink key={m.key} to={m.base} end={m.base === '/'} title={m.name} aria-current={active ? 'page' : undefined}
                  className={clsx('group relative flex h-9 items-center gap-2.5 rounded-md px-2 text-[13.5px] transition-colors',
                    collapsed && 'justify-center',
                    active ? 'bg-mist font-semibold text-midnight' : 'font-medium text-text2 hover:bg-subtle hover:text-midnight')}>
                  {active && <span className="absolute -left-2.5 top-1.5 bottom-1.5 w-[3px] rounded-r-full bg-cobalt" aria-hidden />}
                  <span className="relative inline-flex size-5 shrink-0 items-center justify-center">
                    <m.icon className={clsx('size-[17px]', active ? 'text-midnight' : 'text-[#667085] group-hover:text-text2')} strokeWidth={1.9} />
                    {collapsed && <span className="absolute -right-1 -top-0.5 size-1.5 rounded-full" style={{ background: mt.hex }} aria-hidden />}
                  </span>
                  {!collapsed && <span className="flex-1 truncate">{m.name}</span>}
                  {!collapsed && <span className="size-1.5 shrink-0 rounded-full" style={{ background: mt.hex }} aria-hidden />}
                </NavLink>
              )
            })}
          </div>
        </nav>
        {/* Where AI runs is visible on every page, worded from the server's own deployment and engine settings */}
        {deployment.known && (() => {
          const [line1, line2] = deployment.hospitalAI ? ['Local AI running', 'Inside the hospital network']
            : [deployment.demoAI ? 'AI: demonstration mode' : 'AI engines on this server', deployment.cloud ? 'Staging environment' : 'Hospital server']
          const dot = deployment.hospitalAI ? 'bg-[#12b76a]' : 'bg-[#fdb022]'
          return (
            <div className={clsx('border-t border-line', collapsed ? 'px-2 py-3' : 'px-4 py-3')}>
              <div className={clsx('flex items-center gap-2', collapsed && 'justify-center')} title={`${line1}. ${line2}.`}>
                <span className="relative inline-flex size-2 shrink-0"><span className={clsx('absolute inset-0 rounded-full', dot)} /><span className={clsx('absolute -inset-1 rounded-full opacity-20', dot)} /></span>
                {!collapsed && <div className="min-w-0 text-[12px] leading-tight"><div className="font-medium text-midnight">{line1}</div><div className="text-text3">{line2}</div></div>}
              </div>
            </div>
          )
        })()}
        <button onClick={() => setCollapsed(!collapsed)} className="flex h-10 items-center justify-center border-t border-line text-[#667085] hover:bg-subtle hover:text-midnight cursor-pointer" aria-label={collapsed ? 'Expand menu' : 'Collapse menu'}>
          {collapsed ? <ChevronsRight className="size-4" /> : <ChevronsLeft className="size-4" />}
        </button>
      </aside>

      {/* Main */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line bg-white px-6">
          <div className="flex min-w-0 items-center gap-1.5 text-[14px]">
            <span className="hidden text-text3 sm:inline">{me?.organisation.name ?? 'Meghna Hospital'}</span>
            <ChevronRight className="hidden size-3.5 text-[#98a2b3] sm:inline" aria-hidden />
            <span className="inline-flex items-center gap-2 font-semibold"><span className="size-2 rounded-full" style={{ background: moduleTheme[mod.key].hex }} aria-hidden />{mod.name}</span>
          </div>
          <SampleDataChip />
          <div className="ml-4 hidden h-9 max-w-sm flex-1 items-center gap-2 rounded-lg border border-line bg-subtle px-3 md:flex focus-within:border-cobalt focus-within:bg-white focus-within:ring-[3px] focus-within:ring-cobalt/15">
            <Search className="size-4 text-[#98a2b3]" aria-hidden /><input aria-label="Search" placeholder="Search patients, files, notes" className="flex-1 bg-transparent text-[13.5px] outline-none placeholder:text-[#98a2b3]" />
          </div>
          <div className="ml-auto flex items-center gap-1">
            <DictionaryButton />
            <NavLink to="/tasks"><IconButton icon={Bell} label="My tasks" /></NavLink>
            <span className="mx-2 h-6 w-px bg-line" aria-hidden />
            {me && (
              <div className="flex items-center gap-2.5">
                <Avatar name={me.full_name} size={30} />
                <div className="hidden text-[13px] leading-tight lg:block"><div className="font-medium">{me.full_name}</div><div className="text-[12px] capitalize text-text3">{role}</div></div>
              </div>
            )}
            <IconButton icon={LogOut} label="Sign out" onClick={signOut} className="ml-1" />
          </div>
        </header>
        {tabs.length > 0 && !blocked && (
          <div className="flex shrink-0 gap-1 overflow-x-auto border-b border-line bg-white px-6">
            {tabs.map((tab) => (
              <NavLink key={tab.to} to={tab.to} end={tab.end}
                className={({ isActive }) => clsx('relative inline-flex h-11 shrink-0 items-center gap-1.5 px-2.5 text-[13.5px] transition-colors',
                  isActive ? 'font-semibold text-midnight after:absolute after:inset-x-2 after:-bottom-px after:h-0.5 after:rounded-full after:bg-cobalt' : 'font-medium text-text3 hover:text-midnight')}>
                <tab.icon className="size-4" strokeWidth={1.9} aria-hidden />{tab.label}
              </NavLink>
            ))}
          </div>
        )}
        <main className="min-h-0 flex-1 overflow-y-auto bg-canvas">
          <div className="mx-auto max-w-[1360px] px-6 py-6">{blocked ? <NoAccess mod={mod} /> : <Suspense fallback={<Loading />}><Outlet /></Suspense>}</div>
        </main>
      </div>
    </div>
  )
}
