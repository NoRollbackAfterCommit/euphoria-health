/**
 * Euphoria Health UI kit — calm clinical enterprise.
 * Neutral surfaces, hairline borders, one primary colour; module colour only as a small accent; status colour only for status.
 * Every module page builds from these so the suite reads as one product.
 */
import clsx from 'clsx'
import {
  AlertTriangle, Check, CheckCircle2, ChevronLeft, ChevronRight, CircleDot, Cpu, FileSearch, Info, Inbox, Loader2, ShieldCheck, X,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { Link } from 'react-router-dom'
import { initials } from '../lib/format'
import { useDeployment } from '../lib/deployment'
import { moduleTheme } from '../modules/theme'
import type { ModuleKey } from '../modules/types'

export { clsx }

/* ---------------------------------------------------------------- Buttons */

type BtnVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'success'
export function Button({
  variant = 'primary', icon: Icon, loading, className, children, size = 'md', ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: BtnVariant; icon?: LucideIcon; loading?: boolean; size?: 'sm' | 'md' | 'lg' }) {
  return (
    <button
      {...rest}
      disabled={rest.disabled || loading}
      className={clsx(
        'inline-flex items-center justify-center gap-1.5 rounded-lg font-medium whitespace-nowrap transition-colors duration-150 disabled:opacity-50 disabled:pointer-events-none cursor-pointer',
        size === 'sm' && 'h-8 px-2.5 text-[13px]',
        size === 'md' && 'h-9 px-3.5 text-[14px]',
        size === 'lg' && 'h-10 px-4 text-[14px]',
        variant === 'primary' && 'bg-cobalt text-white shadow-[var(--shadow-raise)] hover:bg-cobalt-hover',
        variant === 'secondary' && 'bg-white text-midnight border border-strong-line shadow-[var(--shadow-raise)] hover:bg-subtle',
        variant === 'ghost' && 'text-cobalt-text hover:bg-cobalt-tint',
        variant === 'danger' && 'bg-critical text-white hover:bg-[#912018]',
        variant === 'success' && 'bg-good text-white hover:bg-[#055c38]',
        className,
      )}
    >
      {loading ? <Loader2 className="size-4 animate-spin" /> : Icon && <Icon className="size-4" strokeWidth={2} />}
      {children}
    </button>
  )
}

export function IconButton({ icon: Icon, label, className, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { icon: LucideIcon; label: string }) {
  return (
    <button {...rest} title={label} aria-label={label}
      className={clsx('inline-flex size-9 items-center justify-center rounded-lg text-text2 hover:bg-mist hover:text-midnight transition-colors cursor-pointer', className)}>
      <Icon className="size-[18px]" strokeWidth={1.75} />
    </button>
  )
}

/* ---------------------------------------------------------------- Surfaces */

export function Card({ className, children, accent, ...rest }: { className?: string; children: ReactNode; accent?: ModuleKey } & React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div {...rest} className={clsx('rounded-[10px] bg-white border border-line', accent && 'border-t-2', accent && moduleTheme[accent].border, className)}>
      {children}
    </div>
  )
}

export function Panel({ title, icon: Icon, action, children, className, color = 'platform', bodyClass }: {
  title?: ReactNode; icon?: LucideIcon; action?: ReactNode; children: ReactNode; className?: string; color?: ModuleKey; bodyClass?: string
}) {
  return (
    <Card className={clsx('p-5', className)}>
      {(title || action) && (
        <div className="mb-4 flex min-h-8 items-center gap-2.5">
          {Icon && <Icon className="size-4 shrink-0" style={{ color: moduleTheme[color].hex }} strokeWidth={2} aria-hidden />}
          <h2 className="flex-1 text-[15px] leading-6">{title}</h2>
          {action}
        </div>
      )}
      <div className={bodyClass}>{children}</div>
    </Card>
  )
}

/** The one dark summary panel on a page (solid Midnight, no decoration). */
export function DarkPanel({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={clsx('rounded-[10px] bg-midnight text-white p-5', className)}>
      {children}
    </div>
  )
}

/* ---------------------------------------------------------------- Icons & avatars */

/**
 * A small icon on a faint module tint. `solid` is kept for older call sites and renders the same quiet style:
 * the suite never uses full-colour icon tiles.
 */
export function IconBubble({ icon: Icon, color = 'platform', size = 'md' }: { icon: LucideIcon; color?: ModuleKey; size?: 'sm' | 'md' | 'lg' | 'xl'; solid?: boolean }) {
  const t = moduleTheme[color]
  return (
    <span
      className={clsx('inline-flex shrink-0 items-center justify-center rounded-lg',
        size === 'sm' && 'size-7 rounded-md', size === 'md' && 'size-8', size === 'lg' && 'size-9', size === 'xl' && 'size-12 rounded-[10px]')}
      style={{ background: t.tint, color: t.textHex }}
    >
      <Icon className={clsx(size === 'sm' && 'size-3.5', size === 'md' && 'size-4', size === 'lg' && 'size-[18px]', size === 'xl' && 'size-6')} strokeWidth={1.9} aria-hidden />
    </span>
  )
}

/** Initials on a quiet tint; the tint is stable per name so people are recognisable in long lists. */
const avatarTints: [string, string][] = [
  ['#E8ECFB', '#2F47AD'], ['#F3EEF9', '#5E43A3'], ['#EAF5F3', '#0B6A62'], ['#FBF1E6', '#8A5410'],
  ['#F9EEF3', '#8E3A5C'], ['#ECF5EF', '#2C6B42'], ['#EBF2FA', '#285E96'], ['#EEF0F3', '#344054'],
]
export function Avatar({ name, size = 36 }: { name: string; size?: number }) {
  const [bg, fg] = avatarTints[[...name].reduce((a, ch) => a + ch.charCodeAt(0), 0) % avatarTints.length]
  return (
    <span className="inline-flex shrink-0 items-center justify-center rounded-full font-semibold"
      style={{ width: size, height: size, fontSize: Math.round(size * 0.36), background: bg, color: fg }} title={name}>
      {initials(name)}
    </span>
  )
}

/* ---------------------------------------------------------------- Chips */

export type Status = 'critical' | 'watch' | 'good' | 'info' | 'neutral'
const statusIcon: Record<Status, LucideIcon> = { critical: AlertTriangle, watch: CircleDot, good: CheckCircle2, info: Info, neutral: CircleDot }

/** Status is always written in words; colour and icon support it. */
export function StatusChip({ status, children, icon }: { status: Status; children: ReactNode; icon?: LucideIcon }) {
  const Icon = icon ?? statusIcon[status]
  return (
    <span className={clsx('inline-flex h-6 items-center gap-1 rounded-md px-2 text-[12px] font-medium whitespace-nowrap',
      status === 'critical' && 'bg-critical-bg text-critical', status === 'watch' && 'bg-watch-bg text-watch',
      status === 'good' && 'bg-good-bg text-good', status === 'info' && 'bg-info-bg text-info', status === 'neutral' && 'bg-neutral-bg text-neutral')}>
      <Icon className="size-3.5 shrink-0" strokeWidth={2} aria-hidden />
      {children}
    </span>
  )
}

/**
 * Classes for small status badges (counters, scores, day dots): status tint, same-hue text (AA), hairline border.
 * Pair with the `border` class. Status colours are for status only; categorical labels use chartTintStyle.
 */
export const statusTone: Record<Status, string> = {
  critical: 'border-[#FECDCA] bg-critical-bg text-critical', watch: 'border-[#F7D9A8] bg-watch-bg text-watch',
  good: 'border-[#ABEFC6] bg-good-bg text-good', info: 'border-[#C7D0FB] bg-info-bg text-info', neutral: 'border-line bg-neutral-bg text-neutral',
}

/** Status chip straight from a module's state map entry (label + status, optional icon). */
export type StatusMeta = { label: string; status: Status; icon?: LucideIcon }
export const MetaChip = ({ m }: { m: StatusMeta }) => <StatusChip status={m.status} icon={m.icon}>{m.label}</StatusChip>

/** Where an AI-read value came from, e.g. "Discharge summary, p. 3". */
export function SourceChip({ children, onClick }: { children: ReactNode; onClick?: () => void }) {
  return (
    <button type="button" onClick={onClick} className="inline-flex h-6 items-center gap-1 rounded-md border border-[#d9dffb] bg-cobalt-tint px-1.5 text-[12px] font-medium text-cobalt-text hover:bg-[#e2e7ff] cursor-pointer">
      <FileSearch className="size-3.5" strokeWidth={2} />{children}
    </button>
  )
}

/** Filter chip. Selected state is the one primary colour for every module, so filters read the same everywhere. */
export function Chip({ children, icon: Icon, active, onClick }: { children: ReactNode; color?: ModuleKey; icon?: LucideIcon; active?: boolean; onClick?: () => void }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={active}
      className={clsx('inline-flex h-8 items-center gap-1.5 rounded-lg border px-2.5 text-[13px] font-medium transition-colors cursor-pointer',
        active ? 'border-[#b8c3fb] bg-cobalt-tint text-cobalt-text' : 'border-line bg-white text-text2 hover:border-strong-line hover:text-midnight')}>
      {Icon && <Icon className="size-3.5" strokeWidth={2} aria-hidden />}{children}
    </button>
  )
}

/**
 * Marks the demo hospital on hosted staging/demo servers. The records come
 * from the server (they are live; actions are saved), but the hospital, staff
 * and patients are invented. Hidden on a hospital's own server.
 */
export function SampleDataChip() {
  const dep = useDeployment()
  if (!dep.known || !dep.cloud) return null
  return (
    <span title="The hospital, staff and patients are sample records. The data is live from the server and actions are saved."
      className="inline-flex h-6 items-center gap-1.5 rounded-md border border-[#f3d9b1] bg-watch-bg px-2 text-[12px] font-medium text-watch">
      <span className="size-1.5 rounded-full bg-[#d97706]" aria-hidden />Demo hospital
    </span>
  )
}

export function LocalAIBadge({ label = 'Runs on local AI' }: { label?: string }) {
  return (
    <span className="inline-flex h-6 items-center gap-1.5 rounded-md border border-line bg-subtle px-2 text-[12px] font-medium text-text2">
      <Cpu className="size-3.5 text-[#0b6a62]" strokeWidth={2} aria-hidden />{label}
    </span>
  )
}

/* ---------------------------------------------------------------- Numbers & visuals */

export function StatTile({ icon: Icon, label, value, sub, color = 'platform', trend, onClick }: {
  icon: LucideIcon; label: string; value: ReactNode; sub?: ReactNode; color?: ModuleKey; trend?: number[]; onClick?: () => void
}) {
  return (
    <Card className={clsx('flex items-end gap-3 px-4 py-3.5', onClick && 'cursor-pointer transition-colors hover:border-strong-line hover:bg-subtle')} onClick={onClick}>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5 text-[12.5px] font-medium text-text3">
          <Icon className="size-3.5 shrink-0" style={{ color: moduleTheme[color].hex }} strokeWidth={2} aria-hidden />
          <span className="truncate">{label}</span>
        </div>
        <div className="mt-1 text-[24px] leading-8 font-semibold tabular-nums tracking-[-0.01em]">{value}</div>
        {sub && <div className="text-[12.5px] text-text2">{sub}</div>}
      </div>
      {trend && <Sparkline data={trend} color={moduleTheme[color].hex} />}
    </Card>
  )
}

export function Sparkline({ data, color = '#3B5BDB', width = 80, height = 28 }: { data: number[]; color?: string; width?: number; height?: number }) {
  if (data.length < 2) return null
  const min = Math.min(...data), max = Math.max(...data), span = max - min || 1
  const pts = data.map((v, i) => [(i / (data.length - 1)) * width, height - 3 - ((v - min) / span) * (height - 6)])
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' ')
  const id = `sp${color.slice(1)}`
  return (
    <svg width={width} height={height} className="shrink-0" aria-hidden>
      <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={color} stopOpacity=".14" /><stop offset="1" stopColor={color} stopOpacity="0" /></linearGradient></defs>
      <path d={`${d} L${width},${height} L0,${height} Z`} fill={`url(#${id})`} />
      <path d={d} fill="none" stroke={color} strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function ProgressRing({ value, max = 100, size = 64, stroke = 5, color = '#3B5BDB', label }: { value: number; max?: number; size?: number; stroke?: number; color?: string; label?: ReactNode }) {
  const r = (size - stroke) / 2, c = 2 * Math.PI * r, pct = Math.max(0, Math.min(1, value / max))
  return (
    <span className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} stroke="#EAECF0" strokeWidth={stroke} fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth={stroke} fill="none" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - pct)} style={{ transition: 'stroke-dashoffset .6s ease' }} />
      </svg>
      <span className="absolute text-[12px] font-semibold tabular-nums">{label ?? `${Math.round(pct * 100)}%`}</span>
    </span>
  )
}

export function ProgressBar({ value, max = 100, color = '#3B5BDB', className }: { value: number; max?: number; color?: string; className?: string }) {
  return (
    <div className={clsx('h-1.5 w-full rounded-full bg-[#eaecf0] overflow-hidden', className)}>
      <div className="h-full rounded-full transition-all" style={{ width: `${Math.min(100, (value / max) * 100)}%`, background: color }} />
    </div>
  )
}

/** Step tracker, e.g. claim stages. */
export function Steps({ steps, current, color = 'platform' }: { steps: string[]; current: number; color?: ModuleKey }) {
  const hex = moduleTheme[color].hex
  return (
    <div className="flex items-center gap-1">
      {steps.map((s, i) => (
        <div key={s} className="flex flex-1 flex-col items-center gap-1.5 min-w-0">
          <div className="flex w-full items-center">
            <div className="h-px flex-1" style={{ background: i === 0 ? 'transparent' : i <= current ? hex : '#E4E7EC' }} />
            <span className="mx-1 inline-flex size-6 shrink-0 items-center justify-center rounded-full text-[11.5px] font-semibold tabular-nums"
              style={i < current ? { background: hex, color: '#fff' } : i === current ? { background: '#fff', color: hex, border: `1.5px solid ${hex}` } : { background: '#fff', color: '#667085', border: '1px solid #D0D5DD' }}>
              {i < current ? <Check className="size-3.5" strokeWidth={2.5} /> : i + 1}
            </span>
            <div className="h-px flex-1" style={{ background: i === steps.length - 1 ? 'transparent' : i < current ? hex : '#E4E7EC' }} />
          </div>
          <span className={clsx('text-[12px] text-center truncate w-full', i === current ? 'font-medium text-midnight' : 'text-text3')}>{s}</span>
        </div>
      ))}
    </div>
  )
}

/* ---------------------------------------------------------------- Page furniture */

/**
 * Module home header: title, one-line description, actions on the right, and an optional row of key figures.
 * Same shape as PageTitle so every page opens the same way. The module shows as a small tinted icon, never a banner.
 */
export function ModuleHero({ module, icon: Icon, title, subtitle, actions, stats }: {
  module: ModuleKey; icon: LucideIcon; title: ReactNode; subtitle?: ReactNode; actions?: ReactNode
  stats?: { label: string; value: ReactNode; icon?: LucideIcon }[]
}) {
  const t = moduleTheme[module]
  return (
    <div data-page-header className="mb-6 animate-fade">
      <div className="flex flex-wrap items-start gap-3">
        <span className="mt-0.5 inline-flex size-9 shrink-0 items-center justify-center rounded-lg border border-line bg-white" style={{ color: t.hex }}>
          <Icon className="size-[18px]" strokeWidth={1.9} aria-hidden />
        </span>
        <div className="min-w-[200px] flex-1">
          <h1 className="text-[21px] leading-7">{title}</h1>
          {subtitle && <p className="mt-0.5 text-[14px] text-text2">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {stats && stats.length > 0 && (
        <dl className="mt-5 grid overflow-hidden rounded-[10px] border border-line bg-white sm:grid-cols-2 lg:grid-flow-col lg:auto-cols-fr lg:grid-cols-none">
          {stats.map((s, i) => (
            <div key={s.label} className={clsx('px-4 py-3', i > 0 && 'border-t border-line sm:border-t-0 lg:border-l')}>
              <dt className="flex items-center gap-1.5 text-[12.5px] font-medium text-text3">
                {s.icon && <s.icon className="size-3.5" strokeWidth={2} aria-hidden />}<span className="inline-block first-letter:uppercase">{s.label}</span>
              </dt>
              <dd className="mt-0.5 text-[22px] leading-7 font-semibold tabular-nums tracking-[-0.01em]">{s.value}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  )
}

/** Page header for every non-home page: optional back link, title, description, actions on the right. */
export function PageTitle({ title, subtitle, actions, back }: { title: ReactNode; subtitle?: ReactNode; actions?: ReactNode; back?: { to: string; label: string } }) {
  return (
    <div data-page-header className="mb-6 animate-fade">
      {back && <BackLink to={back.to} label={back.label} />}
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-[21px] leading-7">{title}</h1>
          {subtitle && <p className="mt-0.5 text-[14px] text-text2">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </div>
  )
}

export function BackLink({ to, label }: { to: string; label: string }) {
  return (
    <nav aria-label="Breadcrumb" className="mb-2">
      <Link to={to} className="inline-flex items-center gap-1 text-[13px] font-medium text-text3 hover:text-cobalt-text">
        <ChevronLeft className="size-3.5" /><span className="inline-block first-letter:uppercase">{label}</span>
      </Link>
    </nav>
  )
}

/** Action bar that sticks to the bottom of a long review or form page. */
export function StickyBar({ children }: { children: ReactNode }) {
  return <Card className="sticky bottom-4 z-10 flex flex-wrap items-center gap-3 px-4 py-3 shadow-[var(--shadow-overlay)]">{children}</Card>
}

/** "A person decides": every review screen ends with this bar. */
export function ApprovalBar({ who, role, primary, onPrimary, onSendBack, loading, done, primaryIcon = ShieldCheck }: {
  who: string; role: string; primary: string; onPrimary: () => void; onSendBack?: () => void; loading?: boolean
  done?: { by: string; at: string } | null; primaryIcon?: LucideIcon
}) {
  if (done) {
    return (
      <Card className="flex items-center gap-3 px-4 py-3 bg-good-bg border-[#abefc6]">
        <CheckCircle2 className="size-5 text-good" />
        <div className="text-[14px]"><b>Approved by {done.by}</b> <span className="text-text2">· {done.at}</span></div>
      </Card>
    )
  }
  return (
    <StickyBar>
      <Avatar name={who} size={32} />
      <div className="flex-1 text-[14px]">You are approving as <b>{who}</b>, <span className="text-text2">{role}</span></div>
      {onSendBack && <Button variant="secondary" onClick={onSendBack}>Send back</Button>}
      <Button icon={primaryIcon} onClick={onPrimary} loading={loading}>{primary}</Button>
    </StickyBar>
  )
}

export function EmptyState({ icon: Icon = Inbox, title, hint, action, color = 'platform' }: { icon?: LucideIcon; title: string; hint?: string; action?: ReactNode; color?: ModuleKey }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-12 text-center">
      <span className="mb-1 inline-flex size-10 items-center justify-center rounded-lg border border-line bg-subtle" style={{ color: moduleTheme[color].hex }}>
        <Icon className="size-5" strokeWidth={1.8} aria-hidden />
      </span>
      <div className="text-[15px] font-semibold">{title}</div>
      {hint && <p className="max-w-sm text-text2 text-[14px]">{hint}</p>}
      {action}
    </div>
  )
}

export function Loading({ label = 'Loading' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-16 text-[13px] text-text3" role="status">
      <Loader2 className="size-4 animate-spin" />{label}
    </div>
  )
}

export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  return (
    <EmptyState icon={AlertTriangle} color="infection" title="This did not load"
      hint={error instanceof Error ? error.message : 'Check the server is running, then try again.'}
      action={retry && <Button variant="secondary" onClick={retry}>Try again</Button>} />
  )
}

/** Shows loading / error / content for a react-query result. */
export function Async<T>({ q, children }: { q: { data: T | undefined; isLoading: boolean; error: unknown; refetch: () => void }; children: (d: T) => ReactNode }) {
  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorState error={q.error} retry={() => q.refetch()} />
  if (q.data === undefined) return null
  return <>{children(q.data)}</>
}

/* ---------------------------------------------------------------- Tables & lists */

export type Column<T> = { key: string; header: ReactNode; render: (row: T) => ReactNode; className?: string }
export function DataTable<T>({ rows, columns, onRowClick, selectedKey, rowKey, empty }: {
  rows: T[]; columns: Column<T>[]; onRowClick?: (r: T) => void; selectedKey?: string; rowKey: (r: T) => string; empty?: ReactNode
}) {
  if (!rows.length) return <>{empty ?? <EmptyState title="Nothing here yet" />}</>
  return (
    <div className="overflow-x-auto lg:overflow-x-visible">
      <table className="w-full text-[14px] tabular-nums">
        <thead>
          <tr className="text-left text-[12px] text-text3">
            {columns.map((c) => <th key={c.key} scope="col" className={clsx('sticky top-0 z-[1] bg-subtle px-3 py-2 font-medium border-y border-line first:rounded-l-none', c.className)}>{c.header}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const k = rowKey(r)
            return (
              <tr key={k} onClick={onRowClick && (() => onRowClick(r))}
                className={clsx('border-b border-line last:border-0 transition-colors', onRowClick && 'cursor-pointer hover:bg-subtle', selectedKey === k && 'bg-cobalt-tint/70')}>
                {columns.map((c) => <td key={c.key} className={clsx('px-3 py-2.5 align-middle', c.className)}>{c.render(r)}</td>)}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

/** A clickable list row with a coloured icon, used for queues. */
export function QueueRow({ icon, color = 'platform', title, meta, right, onClick, active }: {
  icon: LucideIcon; color?: ModuleKey; title: ReactNode; meta?: ReactNode; right?: ReactNode; onClick?: () => void; active?: boolean
}) {
  return (
    <div onClick={onClick}
      className={clsx('group flex items-center gap-3 rounded-lg border px-3 py-2.5 transition-colors bg-white', onClick && 'cursor-pointer hover:border-strong-line hover:bg-subtle',
        active ? 'border-[#b8c3fb] bg-cobalt-tint/50' : 'border-line')}>
      <IconBubble icon={icon} color={color} />
      <div className="min-w-0 flex-1">
        <div className="font-medium truncate">{title}</div>
        {meta && <div className="text-[12.5px] text-text3 truncate">{meta}</div>}
      </div>
      {right}
      {onClick && !right && <ChevronRight className="size-4 shrink-0 text-[#98a2b3] group-hover:text-text2" aria-hidden />}
    </div>
  )
}

/* ---------------------------------------------------------------- Tabs */

/** Segmented control: grey track, the selected item is a white raised segment. */
export function Tabs<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: { value: T; label: string; icon?: LucideIcon; count?: number }[]; color?: ModuleKey }) {
  return (
    <div role="group" className="inline-flex flex-wrap gap-0.5 rounded-lg border border-line bg-mist p-0.5">
      {items.map((it) => {
        const on = it.value === value
        return (
          <button key={it.value} type="button" aria-pressed={on} onClick={() => onChange(it.value)}
            className={clsx('inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] font-medium transition-colors cursor-pointer',
              on ? 'bg-white text-midnight shadow-[0_1px_2px_rgb(16_24_40/0.08)] ring-1 ring-line' : 'text-text2 hover:text-midnight')}>
            {it.icon && <it.icon className="size-3.5" strokeWidth={2} aria-hidden />}{it.label}
            {it.count != null && <span className={clsx('rounded px-1 text-[11.5px] tabular-nums', on ? 'bg-mist text-text2' : 'bg-white/70 text-text3')}>{it.count}</span>}
          </button>
        )
      })}
    </div>
  )
}

/* ---------------------------------------------------------------- Forms */

export function Field({ label, help, error, children }: { label: string; help?: string; error?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[13px] font-medium text-[#344054]">{label}</span>
      {children}
      {(error || help) && <span className={clsx('mt-1 block text-[12.5px]', error ? 'text-critical' : 'text-text3')}>{error ?? help}</span>}
    </label>
  )
}
const inputCls = 'w-full rounded-lg border border-strong-line bg-white px-3 text-[14px] shadow-[var(--shadow-raise)] outline-none transition-colors placeholder:text-[#98a2b3] focus:border-cobalt focus:ring-[3px] focus:ring-cobalt/15'
export const Input = (p: InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={clsx(inputCls, 'h-9', p.className)} />
export const Textarea = (p: TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea {...p} className={clsx(inputCls, 'py-2 min-h-24', p.className)} />
export const Select = (p: SelectHTMLAttributes<HTMLSelectElement>) => <select {...p} className={clsx(inputCls, 'h-9 pr-8', p.className)} />

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label?: string }) {
  return (
    <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)} className="inline-flex items-center gap-2 cursor-pointer">
      <span className={clsx('relative h-5 w-9 rounded-full transition-colors', checked ? 'bg-cobalt' : 'bg-strong-line')}>
        <span className={clsx('absolute top-0.5 size-4 rounded-full bg-white shadow-sm transition-all', checked ? 'left-[18px]' : 'left-0.5')} />
      </span>
      {label && <span className="text-[14px]">{label}</span>}
    </button>
  )
}

/* ---------------------------------------------------------------- Overlays */

export function Modal({ open, onClose, title, children, footer, wide }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  useEffect(() => {
    if (!open) return
    const h = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0e1633]/40 p-4 animate-fade" onClick={onClose}>
      <div role="dialog" aria-modal="true" className={clsx('w-full rounded-xl border border-line bg-white shadow-[var(--shadow-overlay)]', wide ? 'max-w-3xl' : 'max-w-lg')} onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 border-b border-line px-5 py-3.5">
          <h2 className="flex-1 text-[16px]">{title}</h2>
          <IconButton icon={X} label="Close" onClick={onClose} />
        </div>
        <div className="max-h-[70vh] overflow-y-auto p-5">{children}</div>
        {footer && <div className="flex justify-end gap-2 rounded-b-xl border-t border-line bg-subtle px-5 py-3">{footer}</div>}
      </div>
    </div>
  )
}

/** A drawn document page with pale text bars and a highlight box on the source line. */
export function DocumentPreview({ title, lines = 18, highlight, color = '#3B5BDB' }: { title: string; lines?: number; highlight?: number; color?: string }) {
  return (
    <div className="rounded-lg border border-line bg-white p-5 shadow-[var(--shadow-raise)]">
      <div className="mb-3 flex items-center gap-2"><span className="h-2.5 w-24 rounded bg-[#344054]/70" /><span className="ml-auto text-[12px] text-text3">{title}</span></div>
      <div className="space-y-2.5">
        {Array.from({ length: lines }).map((_, i) => (
          <div key={i} className={clsx('h-2.5 rounded', i === highlight ? '' : 'bg-line')}
            style={i === highlight ? { background: `${color}22`, outline: `2px solid ${color}`, outlineOffset: 3 } : { width: `${55 + ((i * 37) % 45)}%` }} />
        ))}
      </div>
    </div>
  )
}
