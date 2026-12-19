import { Bell, ChevronsLeft, ChevronsRight, Cpu, LogOut, Search } from 'lucide-react'
import { Suspense, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { Avatar, clsx, IconButton, Loading, SampleDataChip } from '../components/ui'
import { accessModuleForPath, useAuth } from '../lib/auth'
import { MODULES } from '../modules/registry'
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
  const mod = currentModule(pathname)
  const t = moduleTheme[mod.key]
  // Rail and tabs show only what the user's roles allow; direct links to anything else show "No access".
  const allowed = (path: string, key: string) => { const m = accessModuleForPath(path, key); return m === null || can(m) }
  const railModules = MODULES.filter((m) => allowed(m.base, m.key))
  const tabs = mod.tabs.filter((tab) => allowed(tab.to, mod.key))
  const blocked = !allowed(pathname, mod.key)

  return (
    <div className="flex h-full">
      {/* Navigation rail */}
      <aside className={clsx('relative flex shrink-0 flex-col bg-midnight text-white transition-all', collapsed ? 'w-[76px]' : 'w-[244px]')}>
        <div className="flex items-center gap-2.5 px-4 pt-5 pb-4">
          <img src="/favicon.svg" className="size-9" alt="" />
          {!collapsed && <div className="leading-tight"><div className="font-heading text-[17px]">Euphoria Health</div><div className="text-[12px] text-white/60">{me?.organisation.name ?? 'Meghna Hospital'}</div></div>}
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto px-3">
          {railModules.map((m) => {
            const mt = moduleTheme[m.key]
            const active = m.key === mod.key
            return (
              <NavLink key={m.key} to={m.base} end={m.base === '/'} title={m.name}
                className={clsx('group flex items-center gap-3 rounded-xl px-2.5 py-2 transition', active ? 'bg-rail' : 'hover:bg-white/5')}>
                <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-xl transition"
                  style={{ background: active ? `linear-gradient(135deg, ${mt.hex}, ${mt.hex2})` : `${mt.hex}26`, color: active ? '#fff' : mt.hex }}>
                  <m.icon className="size-[18px]" strokeWidth={2} />
                </span>
                {!collapsed && <span className={clsx('text-[14px] font-medium', active ? 'text-white' : 'text-white/75 group-hover:text-white')}>{m.name}</span>}
              </NavLink>
            )
          })}
        </nav>
        {/* Local AI is visible on every page */}
        <div className="m-3 rounded-2xl bg-rail p-3">
          <div className="flex items-center gap-2">
            <span className="relative inline-flex size-8 items-center justify-center rounded-lg bg-aqua/20 text-aqua">
              <Cpu className="size-4" /><span className="absolute -right-0.5 -top-0.5 size-2.5 rounded-full bg-[#22C55E] ring-2 ring-rail animate-pulse" />
            </span>
            {!collapsed && <div className="text-[12.5px] leading-tight"><div className="font-semibold">Local AI is running</div><div className="text-white/60">Inside the hospital</div></div>}
          </div>
        </div>
        <button onClick={() => setCollapsed(!collapsed)} className="mx-3 mb-3 flex items-center justify-center rounded-xl py-2 text-white/60 hover:bg-white/5 hover:text-white cursor-pointer" aria-label="Collapse menu">
          {collapsed ? <ChevronsRight className="size-4" /> : <ChevronsLeft className="size-4" />}
        </button>
      </aside>

      {/* Main */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 shrink-0 items-center gap-3 border-b border-line bg-white px-6">
          <div className="h-8 w-1.5 rounded-full" style={{ background: `linear-gradient(${t.hex}, ${t.hex2})` }} />
          <div className="font-heading text-[18px]">{mod.name}</div>
          <SampleDataChip />
          <div className="ml-6 hidden max-w-md flex-1 items-center gap-2 rounded-xl bg-mist px-3 h-10 md:flex">
            <Search className="size-4 text-text3" /><input placeholder="Search patients, files, notes" className="flex-1 bg-transparent outline-none text-[14px]" />
          </div>
          <div className="ml-auto flex items-center gap-1">
            <NavLink to="/tasks"><IconButton icon={Bell} label="My tasks" /></NavLink>
            {me && <div className="ml-2 flex items-center gap-2.5"><Avatar name={me.full_name} size={34} /><div className="hidden text-[13px] leading-tight lg:block"><div className="font-semibold">{me.full_name}</div><div className="text-text3">{me.roles[0]?.replace(/_/g, ' ')}</div></div></div>}
            <IconButton icon={LogOut} label="Sign out" onClick={signOut} />
          </div>
        </header>
        {tabs.length > 0 && !blocked && (
          <div className="flex shrink-0 gap-1 overflow-x-auto border-b border-line bg-white px-6 py-2">
            {tabs.map((tab) => (
              <NavLink key={tab.to} to={tab.to} end={tab.end}
                className={({ isActive }) => clsx('inline-flex h-10 shrink-0 items-center gap-2 rounded-xl px-3.5 text-[14px] font-medium transition', isActive ? 'text-white font-semibold' : 'text-text2 hover:bg-mist')}
                style={({ isActive }) => (isActive ? { background: t.hex } : undefined)}>
                <tab.icon className="size-4" strokeWidth={2} />{tab.label}
              </NavLink>
            ))}
          </div>
        )}
        <main className="min-h-0 flex-1 overflow-y-auto">
          <div className="mx-auto max-w-[1400px] p-6">{blocked ? <NoAccess mod={mod} /> : <Suspense fallback={<Loading />}><Outlet /></Suspense>}</div>
        </main>
      </div>
    </div>
  )
}
