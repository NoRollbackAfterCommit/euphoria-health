/**
 * Euphoria Health UI kit — colourful, icon-first, low-text.
 * Every module page should build from these so the suite feels like one product.
 */
import clsx from 'clsx'
import {
  AlertTriangle, CheckCircle2, ChevronLeft, CircleDot, Cpu, FileSearch, Info, Inbox, Loader2, ShieldCheck, X,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { Link } from 'react-router-dom'
import { initials } from '../lib/format'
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
        'inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition active:scale-[.98] disabled:opacity-50 disabled:pointer-events-none cursor-pointer',
        size === 'sm' && 'h-8 px-3 text-[13px]',
        size === 'md' && 'h-10 px-4 text-[14px]',
        size === 'lg' && 'h-12 px-6 text-[15px]',
        variant === 'primary' && 'bg-cobalt text-white shadow-[0_4px_14px_-4px_rgba(37,69,245,.6)] hover:bg-[#1f3be0]',
        variant === 'secondary' && 'bg-white text-midnight border border-strong-line hover:bg-mist',
        variant === 'ghost' && 'text-cobalt-text hover:bg-cobalt-tint',
        variant === 'danger' && 'bg-critical text-white hover:bg-[#a91f2f]',
        variant === 'success' && 'bg-good text-white hover:bg-[#09653f]',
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
      className={clsx('inline-flex size-9 items-center justify-center rounded-xl text-text2 hover:bg-mist hover:text-midnight transition cursor-pointer', className)}>
      <Icon className="size-[18px]" strokeWidth={1.9} />
    </button>
  )
}

/* ---------------------------------------------------------------- Surfaces */

export function Card({ className, children, accent, ...rest }: { className?: string; children: ReactNode; accent?: ModuleKey } & React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div {...rest} className={clsx('rounded-[16px] bg-white border border-line animate-rise', accent && 'border-t-4', accent && moduleTheme[accent].border, className)}>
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
        <div className="mb-4 flex items-center gap-3">
          {Icon && <IconBubble icon={Icon} color={color} size="sm" />}
          <h2 className="text-[18px] leading-6 flex-1">{title}</h2>
          {action}
        </div>
      )}
      <div className={bodyClass}>{children}</div>
    </Card>
  )
}

/** The one dark summary panel on a page. */
export function DarkPanel({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={clsx('rounded-[16px] bg-midnight text-white p-5 relative overflow-hidden animate-rise', className)}>
      <div className="pointer-events-none absolute -right-10 -top-10 size-40 rounded-full bg-aqua/20 blur-2xl" />
      <div className="pointer-events-none absolute -left-10 -bottom-16 size-40 rounded-full bg-cobalt/40 blur-2xl" />
      <div className="relative">{children}</div>
    </div>
  )
}

/* ---------------------------------------------------------------- Icons & avatars */

export function IconBubble({ icon: Icon, color = 'platform', size = 'md', solid }: { icon: LucideIcon; color?: ModuleKey; size?: 'sm' | 'md' | 'lg' | 'xl'; solid?: boolean }) {
  const t = moduleTheme[color]
  return (
    <span
      className={clsx('inline-flex shrink-0 items-center justify-center rounded-2xl',
        size === 'sm' && 'size-8 rounded-xl', size === 'md' && 'size-11', size === 'lg' && 'size-14', size === 'xl' && 'size-20 rounded-3xl')}
      style={solid ? { background: `linear-gradient(135deg, ${t.hex}, ${t.hex2})`, color: '#fff' } : { background: t.tint, color: t.hex }}
    >
      <Icon className={clsx(size === 'sm' && 'size-4', size === 'md' && 'size-5', size === 'lg' && 'size-7', size === 'xl' && 'size-10')} strokeWidth={1.9} />
    </span>
  )
}

const avatarColors = ['#2545F5', '#EC4899', '#F59E0B', '#14B8A6', '#8B5CF6', '#22C55E', '#F43F5E', '#0EA5E9']
export function Avatar({ name, size = 36 }: { name: string; size?: number }) {
  const c = avatarColors[[...name].reduce((a, ch) => a + ch.charCodeAt(0), 0) % avatarColors.length]
  return (
    <span className="inline-flex shrink-0 items-center justify-center rounded-full font-semibold text-white"
      style={{ width: size, height: size, fontSize: size * 0.38, background: `linear-gradient(135deg, ${c}, ${c}bb)` }} title={name}>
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
    <span className={clsx('inline-flex h-7 items-center gap-1.5 rounded-full px-2.5 text-[12.5px] font-semibold whitespace-nowrap',
      status === 'critical' && 'bg-critical-bg text-critical', status === 'watch' && 'bg-watch-bg text-watch',
      status === 'good' && 'bg-good-bg text-good', status === 'info' && 'bg-info-bg text-info', status === 'neutral' && 'bg-neutral-bg text-neutral')}>
      <Icon className="size-3.5" strokeWidth={2.2} />
      {children}
    </span>
  )
}

/** Where an AI-read value came from, e.g. "Discharge summary, p. 3". */
/** Status chip straight from a module's state map entry (label + status, optional icon). */
export type StatusMeta = { label: string; status: Status; icon?: LucideIcon }
export const MetaChip = ({ m }: { m: StatusMeta }) => <StatusChip status={m.status} icon={m.icon}>{m.label}</StatusChip>

export function SourceChip({ children, onClick }: { children: ReactNode; onClick?: () => void }) {
  return (
    <button type="button" onClick={onClick} className="inline-flex h-6 items-center gap-1 rounded-md bg-cobalt-tint px-2 text-[12.5px] font-semibold text-cobalt-text hover:bg-[#dbe1ff] cursor-pointer">
      <FileSearch className="size-3.5" strokeWidth={2} />{children}
    </button>
  )
}

export function Chip({ children, color = 'platform', icon: Icon, active, onClick }: { children: ReactNode; color?: ModuleKey; icon?: LucideIcon; active?: boolean; onClick?: () => void }) {
  const t = moduleTheme[color]
  return (
    <button type="button" onClick={onClick}
      className={clsx('inline-flex h-8 items-center gap-1.5 rounded-full px-3 text-[13px] font-semibold transition cursor-pointer border', active ? 'text-white border-transparent' : 'bg-white border-line text-text2 hover:border-strong-line')}
      style={active ? { background: t.hex } : undefined}>
      {Icon && <Icon className="size-3.5" strokeWidth={2.2} />}{children}
    </button>
  )
}

export function SampleDataChip() {
  return <span className="inline-flex h-6 items-center rounded-full bg-watch-bg px-2.5 text-[12px] font-semibold text-watch">Sample data</span>
}

export function LocalAIBadge({ label = 'Runs on local AI' }: { label?: string }) {
  return (
    <span className="inline-flex h-6 items-center gap-1.5 rounded-full bg-[#e0fbff] px-2.5 text-[12px] font-semibold text-[#0b7285]">
      <Cpu className="size-3.5" strokeWidth={2.2} />{label}
    </span>
  )
}

/* ---------------------------------------------------------------- Numbers & visuals */

export function StatTile({ icon, label, value, sub, color = 'platform', trend, onClick }: {
  icon: LucideIcon; label: string; value: ReactNode; sub?: ReactNode; color?: ModuleKey; trend?: number[]; onClick?: () => void
}) {
  return (
    <Card className={clsx('p-4 flex items-center gap-4', onClick && 'cursor-pointer hover:shadow-[0_8px_24px_-12px_rgba(14,22,51,.25)] transition')} onClick={onClick}>
      <IconBubble icon={icon} color={color} size="lg" solid />
      <div className="min-w-0 flex-1">
        <div className="text-[28px] leading-8 font-heading">{value}</div>
        <div className="text-[13px] text-text3 font-medium truncate">{label}</div>
        {sub && <div className="text-[12.5px] mt-0.5">{sub}</div>}
      </div>
      {trend && <Sparkline data={trend} color={moduleTheme[color].hex} />}
    </Card>
  )
}

export function Sparkline({ data, color = '#2545F5', width = 84, height = 32 }: { data: number[]; color?: string; width?: number; height?: number }) {
  if (data.length < 2) return null
  const min = Math.min(...data), max = Math.max(...data), span = max - min || 1
  const pts = data.map((v, i) => [(i / (data.length - 1)) * width, height - 3 - ((v - min) / span) * (height - 6)])
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' ')
  const id = `sp${color.slice(1)}`
  return (
    <svg width={width} height={height} className="shrink-0" aria-hidden>
      <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={color} stopOpacity=".35" /><stop offset="1" stopColor={color} stopOpacity="0" /></linearGradient></defs>
      <path d={`${d} L${width},${height} L0,${height} Z`} fill={`url(#${id})`} />
      <path d={d} fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function ProgressRing({ value, max = 100, size = 64, stroke = 7, color = '#2545F5', label }: { value: number; max?: number; size?: number; stroke?: number; color?: string; label?: ReactNode }) {
  const r = (size - stroke) / 2, c = 2 * Math.PI * r, pct = Math.max(0, Math.min(1, value / max))
  return (
    <span className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} stroke="#E1E6F0" strokeWidth={stroke} fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth={stroke} fill="none" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - pct)} style={{ transition: 'stroke-dashoffset .6s ease' }} />
      </svg>
      <span className="absolute text-[13px] font-semibold">{label ?? `${Math.round(pct * 100)}%`}</span>
    </span>
  )
}

export function ProgressBar({ value, max = 100, color = '#2545F5', className }: { value: number; max?: number; color?: string; className?: string }) {
  return (
    <div className={clsx('h-2 w-full rounded-full bg-line overflow-hidden', className)}>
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
            <div className="h-1 flex-1 rounded-full" style={{ background: i === 0 ? 'transparent' : i <= current ? hex : '#E1E6F0' }} />
            <span className="mx-1 inline-flex size-7 shrink-0 items-center justify-center rounded-full text-[12px] font-bold"
              style={i <= current ? { background: hex, color: '#fff' } : { background: '#F3F5FA', color: '#5B6585', border: '1px solid #E1E6F0' }}>
              {i < current ? <CheckCircle2 className="size-4" /> : i + 1}
            </span>
            <div className="h-1 flex-1 rounded-full" style={{ background: i === steps.length - 1 ? 'transparent' : i < current ? hex : '#E1E6F0' }} />
          </div>
          <span className={clsx('text-[12px] text-center truncate w-full', i === current ? 'font-semibold text-midnight' : 'text-text3')}>{s}</span>
        </div>
      ))}
    </div>
  )
}

/* ---------------------------------------------------------------- Page furniture */

export function ModuleHero({ module, icon, title, subtitle, actions, stats }: {
  module: ModuleKey; icon: LucideIcon; title: ReactNode; subtitle?: ReactNode; actions?: ReactNode
  stats?: { label: string; value: ReactNode; icon?: LucideIcon }[]
}) {
  const t = moduleTheme[module]
  const Icon = icon
  return (
    <div className={clsx('relative overflow-hidden rounded-[20px] p-6 text-white bg-gradient-to-br animate-rise', t.gradient)}>
      <div className="pointer-events-none absolute -right-12 -top-16 size-56 rounded-full bg-white/15" />
      <div className="pointer-events-none absolute right-24 -bottom-20 size-40 rounded-full bg-white/10" />
      <Icon className="pointer-events-none absolute right-6 bottom-2 size-28 text-white/15" strokeWidth={1.4} />
      <div className="relative flex flex-wrap items-start gap-4">
        <span className="inline-flex size-14 items-center justify-center rounded-2xl bg-white/20 backdrop-blur"><Icon className="size-7" strokeWidth={1.9} /></span>
        <div className="flex-1 min-w-[200px]">
          <h1 className="text-[28px] leading-9">{title}</h1>
          {subtitle && <p className="text-white/85 text-[14px] mt-0.5">{subtitle}</p>}
        </div>
        {actions && <div className="flex gap-2">{actions}</div>}
      </div>
      {stats && stats.length > 0 && (
        <div className="relative mt-5 flex flex-wrap gap-3">
          {stats.map((s) => (
            <div key={s.label} className="flex items-center gap-2.5 rounded-2xl bg-white/18 bg-white/15 px-3.5 py-2 backdrop-blur">
              {s.icon && <s.icon className="size-4.5 opacity-90" strokeWidth={2} />}
              <span className="text-[22px] leading-7 font-heading">{s.value}</span>
              <span className="text-[12.5px] text-white/85">{s.label}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export function PageTitle({ title, subtitle, actions, back }: { title: ReactNode; subtitle?: ReactNode; actions?: ReactNode; back?: { to: string; label: string } }) {
  return (
    <div className="mb-5">
      {back && <BackLink to={back.to} label={back.label} />}
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-0">
          <h1 className="text-[28px] leading-9">{title}</h1>
          {subtitle && <p className="text-text2 mt-0.5">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
    </div>
  )
}

export function BackLink({ to, label }: { to: string; label: string }) {
  return (
    <Link to={to} className="mb-2 inline-flex items-center gap-1 text-[14px] font-semibold text-cobalt-text hover:underline">
      <ChevronLeft className="size-4" />Back to {label}
    </Link>
  )
}

/** Action bar that sticks to the bottom of a long review or form page. */
export function StickyBar({ children }: { children: ReactNode }) {
  return <Card className="sticky bottom-4 z-10 flex flex-wrap items-center gap-3 px-5 py-3.5 shadow-[0_12px_32px_-12px_rgba(14,22,51,.35)]">{children}</Card>
}

/** "A person decides": every review screen ends with this bar. */
export function ApprovalBar({ who, role, primary, onPrimary, onSendBack, loading, done, primaryIcon = ShieldCheck }: {
  who: string; role: string; primary: string; onPrimary: () => void; onSendBack?: () => void; loading?: boolean
  done?: { by: string; at: string } | null; primaryIcon?: LucideIcon
}) {
  if (done) {
    return (
      <Card className="flex items-center gap-3 px-5 py-3.5 bg-good-bg border-good/30">
        <CheckCircle2 className="size-6 text-good" />
        <div className="text-[14px]"><b>Approved by {done.by}</b> <span className="text-text2">· {done.at}</span></div>
      </Card>
    )
  }
  return (
    <StickyBar>
      <Avatar name={who} size={34} />
      <div className="flex-1 text-[14px]">You are approving as <b>{who}</b>, <span className="text-text2">{role}</span></div>
      {onSendBack && <Button variant="secondary" onClick={onSendBack}>Send back</Button>}
      <Button icon={primaryIcon} onClick={onPrimary} loading={loading}>{primary}</Button>
    </StickyBar>
  )
}

export function EmptyState({ icon: Icon = Inbox, title, hint, action, color = 'platform' }: { icon?: LucideIcon; title: string; hint?: string; action?: ReactNode; color?: ModuleKey }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-14 text-center">
      <IconBubble icon={Icon} color={color} size="xl" />
      <div className="font-heading text-[18px]">{title}</div>
      {hint && <p className="max-w-sm text-text2 text-[14px]">{hint}</p>}
      {action}
    </div>
  )
}

export function Loading({ label = 'Loading' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-16 text-text3">
      <Loader2 className="size-5 animate-spin" />{label}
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
    <div className="overflow-x-auto">
      <table className="w-full text-[14px]">
        <thead>
          <tr className="text-left text-[12.5px] text-text3">
            {columns.map((c) => <th key={c.key} className={clsx('px-3 py-2.5 font-semibold border-b border-line', c.className)}>{c.header}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const k = rowKey(r)
            return (
              <tr key={k} onClick={onRowClick && (() => onRowClick(r))}
                className={clsx('border-b border-line last:border-0 transition', onRowClick && 'cursor-pointer hover:bg-mist', selectedKey === k && 'bg-cobalt-tint/60')}>
                {columns.map((c) => <td key={c.key} className={clsx('px-3 py-3 align-middle', c.className)}>{c.render(r)}</td>)}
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
      className={clsx('flex items-center gap-3 rounded-2xl border px-3.5 py-3 transition bg-white', onClick && 'cursor-pointer hover:-translate-y-px hover:shadow-[0_8px_20px_-12px_rgba(14,22,51,.3)]',
        active ? 'border-cobalt ring-2 ring-cobalt/15' : 'border-line')}>
      <IconBubble icon={icon} color={color} />
      <div className="min-w-0 flex-1">
        <div className="font-semibold truncate">{title}</div>
        {meta && <div className="text-[13px] text-text3 truncate">{meta}</div>}
      </div>
      {right}
    </div>
  )
}

/* ---------------------------------------------------------------- Tabs */

export function Tabs<T extends string>({ value, onChange, items, color = 'platform' }: { value: T; onChange: (v: T) => void; items: { value: T; label: string; icon?: LucideIcon; count?: number }[]; color?: ModuleKey }) {
  const hex = moduleTheme[color].hex
  return (
    <div className="inline-flex flex-wrap gap-1 rounded-2xl bg-white border border-line p-1">
      {items.map((it) => {
        const on = it.value === value
        return (
          <button key={it.value} onClick={() => onChange(it.value)}
            className={clsx('inline-flex h-9 items-center gap-1.5 rounded-xl px-3.5 text-[14px] font-semibold transition cursor-pointer', on ? 'text-white' : 'text-text2 hover:bg-mist')}
            style={on ? { background: hex } : undefined}>
            {it.icon && <it.icon className="size-4" />}{it.label}
            {it.count != null && <span className={clsx('rounded-full px-1.5 text-[12px]', on ? 'bg-white/25' : 'bg-mist')}>{it.count}</span>}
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
      <span className="mb-1.5 block text-[14px] font-medium">{label}</span>
      {children}
      {(error || help) && <span className={clsx('mt-1 block text-[13px]', error ? 'text-critical' : 'text-text3')}>{error ?? help}</span>}
    </label>
  )
}
const inputCls = 'w-full rounded-xl border border-strong-line bg-white px-3 text-[15px] outline-none transition focus:border-cobalt focus:ring-4 focus:ring-cobalt/15'
export const Input = (p: InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={clsx(inputCls, 'h-10', p.className)} />
export const Textarea = (p: TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea {...p} className={clsx(inputCls, 'py-2 min-h-24', p.className)} />
export const Select = (p: SelectHTMLAttributes<HTMLSelectElement>) => <select {...p} className={clsx(inputCls, 'h-10 pr-8', p.className)} />

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label?: string }) {
  return (
    <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)} className="inline-flex items-center gap-2 cursor-pointer">
      <span className={clsx('relative h-6 w-11 rounded-full transition', checked ? 'bg-cobalt' : 'bg-strong-line')}>
        <span className={clsx('absolute top-0.5 size-5 rounded-full bg-white shadow transition-all', checked ? 'left-[22px]' : 'left-0.5')} />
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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-midnight/50 p-4 backdrop-blur-[2px]" onClick={onClose}>
      <div className={clsx('w-full rounded-[20px] bg-white shadow-2xl animate-rise', wide ? 'max-w-3xl' : 'max-w-lg')} onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 border-b border-line px-5 py-4">
          <h2 className="flex-1 text-[18px]">{title}</h2>
          <IconButton icon={X} label="Close" onClick={onClose} />
        </div>
        <div className="max-h-[70vh] overflow-y-auto p-5">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-line px-5 py-3.5">{footer}</div>}
      </div>
    </div>
  )
}

/** A drawn document page with pale text bars and a highlight box on the source line. */
export function DocumentPreview({ title, lines = 18, highlight, color = '#2545F5' }: { title: string; lines?: number; highlight?: number; color?: string }) {
  return (
    <div className="rounded-xl border border-line bg-white p-5 shadow-[0_6px_20px_-12px_rgba(14,22,51,.25)]">
      <div className="mb-3 flex items-center gap-2"><span className="h-3 w-24 rounded bg-midnight/80" /><span className="ml-auto text-[12px] text-text3">{title}</span></div>
      <div className="space-y-2.5">
        {Array.from({ length: lines }).map((_, i) => (
          <div key={i} className={clsx('h-2.5 rounded', i === highlight ? '' : 'bg-line')}
            style={i === highlight ? { background: `${color}22`, outline: `2px solid ${color}`, outlineOffset: 3 } : { width: `${55 + ((i * 37) % 45)}%` }} />
        ))}
      </div>
    </div>
  )
}
