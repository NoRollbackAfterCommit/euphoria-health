/** Shared pieces for the library pages: sub-navigation, drawer, chips, diff table and the per-kind concept detail. */
import { ArrowRight, BookOpen, Clock, Droplet, Dumbbell, FileStack, Inbox, Languages, ListChecks, Ruler, Siren, Utensils, X, type LucideIcon } from 'lucide-react'
import { useEffect, type ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { clsx, IconButton, StatusChip } from '../../../components/ui'
import { ExerciseFigure, FigureShare, libraryGifUrl } from '../../physio/lib'
import {
  arr, changeMeta, flatten, isObj, kindMeta, num, obj, refLabel, show, sourceMeta, str, strs, tri, verifyMeta,
  type Concept, type Json, type JsonObj, type Labels, type Ref,
} from './lib'

/* ---------------------------------------------------------------- Sub navigation */

const NAV: { to: string; label: string; icon: LucideIcon; end?: boolean }[] = [
  { to: '/admin/library', label: 'Sources', icon: BookOpen, end: true },
  { to: '/admin/library/browse', label: 'Browse', icon: FileStack },
  { to: '/admin/library/releases', label: 'Releases', icon: ListChecks },
  { to: '/admin/library/updates', label: 'Catalogue updates', icon: Inbox },
]

export function LibraryNav({ updates }: { updates?: number }) {
  return (
    <nav className="inline-flex flex-wrap gap-0.5 rounded-lg border border-line bg-mist p-0.5" aria-label="Library">
      {NAV.map((n) => (
        <NavLink key={n.to} to={n.to} end={n.end}
          className={({ isActive }) => clsx('inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-[13px] font-medium transition-colors', isActive ? 'bg-white text-midnight shadow-[0_1px_2px_rgb(16_24_40/0.08)] ring-1 ring-line' : 'text-text2 hover:text-midnight')}>
          <n.icon className="size-4" />{n.label}
          {n.to.endsWith('updates') && !!updates && <span className="rounded bg-watch-bg px-1 text-[11.5px] font-semibold text-watch tabular-nums">{updates}</span>}
        </NavLink>
      ))}
    </nav>
  )
}

/* ---------------------------------------------------------------- Drawer */

export function Drawer({ open, onClose, title, children, footer }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; footer?: ReactNode }) {
  useEffect(() => {
    if (!open) return
    const h = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-[#0e1633]/30" onClick={onClose}>
      <aside role="dialog" aria-modal="true" className="flex h-full w-full max-w-[560px] flex-col bg-white shadow-[var(--shadow-overlay)] animate-fade" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 border-b border-line px-5 py-4">
          <div className="min-w-0 flex-1">{title}</div>
          <IconButton icon={X} label="Close" onClick={onClose} />
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-5">{children}</div>
        {footer && <div className="flex flex-wrap items-center justify-end gap-2 border-t border-line px-5 py-3.5">{footer}</div>}
      </aside>
    </div>
  )
}

/* ---------------------------------------------------------------- Chips */

export function KindBubble({ kind, size = 44 }: { kind: string; size?: number }) {
  const m = kindMeta(kind)
  return (
    <span className="inline-flex shrink-0 items-center justify-center rounded-lg border border-line bg-white" title={m.label}
      style={{ width: Math.min(size, 36), height: Math.min(size, 36), color: m.hex }}>
      <m.icon style={{ width: size * 0.5, height: size * 0.5 }} strokeWidth={2} />
    </span>
  )
}

export function KindTag({ kind }: { kind: string }) {
  const m = kindMeta(kind)
  return (
    <span className="inline-flex h-6 items-center gap-1 rounded-md border border-line bg-white px-2 text-[12px] font-medium text-text2">
      <m.icon className="size-3.5" />{m.label}
    </span>
  )
}

export function VerifyBadge({ v }: { v?: string | null }) {
  const m = verifyMeta(v)
  return <StatusChip status={m.status} icon={m.icon}>{m.label}</StatusChip>
}

export function RefChips({ refs }: { refs?: Ref[] | null }) {
  if (!refs?.length) return null
  return (
    <span className="inline-flex flex-wrap gap-1">
      {refs.map((r) => {
        const s = sourceMeta(r.system)
        return (
          <span key={`${r.system}:${r.code}`} title={[r.official_display ?? r.display, r.official_status === 'retired' ? 'retired' : null].filter(Boolean).join(' · ') || undefined}
            className={clsx('inline-flex h-6 items-center gap-1 rounded-md border border-line bg-white px-1.5 font-mono text-[11.5px] font-medium text-text2', r.official_status === 'retired' && 'line-through')}>
            <s.icon className="size-3.5" style={{ color: s.hex }} />{refLabel(r)}
          </span>
        )
      })}
    </span>
  )
}

/** Bengali and Hindi labels on one line. */
export function LabelsLine({ labels, className }: { labels?: Labels | null; className?: string }) {
  const bn = labels?.bn, hi = labels?.hi
  if (!bn && !hi) return null
  return (
    <span className={clsx('inline-flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[13.5px] text-text2', className)}>
      {bn && <span lang="bn"><span className="mr-1 rounded border border-line px-1 text-[10.5px] font-medium text-text3">বাং</span>{bn}</span>}
      {hi && <span lang="hi"><span className="mr-1 rounded border border-line px-1 text-[10.5px] font-medium text-text3">हि</span>{hi}</span>}
    </span>
  )
}

export function ChangeChip({ change, n }: { change: string; n?: number }) {
  const m = changeMeta(change)
  return (
    <span className="inline-flex h-6 items-center gap-1 rounded-md px-2 text-[12px] font-medium" style={{ background: m.bg, color: m.hex }}>
      {n != null && <b>{n}</b>}{m.label}
    </span>
  )
}

/* ---------------------------------------------------------------- Diff */

/** Field-by-field before/after table; unchanged fields are hidden unless `all`. */
export function DiffTable({ before, after, all }: { before?: JsonObj | null; after?: JsonObj | null; all?: boolean }) {
  const b = flatten(before), a = flatten(after)
  const keys = [...new Set([...Object.keys(b), ...Object.keys(a)])].filter((key) => key !== 'id')
  const rows = keys.map((key) => ({ key, b: b[key], a: a[key], same: JSON.stringify(b[key] ?? null) === JSON.stringify(a[key] ?? null) })).filter((r) => all || !r.same)
  if (!rows.length) return <p className="text-[13px] text-text3">No field changes.</p>
  return (
    <div className="overflow-hidden rounded-lg border border-line">
      <div className="grid grid-cols-[minmax(90px,140px)_1fr_1fr] bg-mist text-[12px] font-semibold text-text3">
        <span className="px-3 py-1.5">Field</span><span className="px-3 py-1.5">Before</span><span className="px-3 py-1.5">After</span>
      </div>
      {rows.map((r) => (
        <div key={r.key} className="grid grid-cols-[minmax(90px,140px)_1fr_1fr] border-t border-line text-[13px]">
          <span className="px-3 py-2 font-semibold text-text2">{r.key.replace(/_/g, ' ')}</span>
          <span className={clsx('px-3 py-2 break-words', !r.same && 'bg-[#FEF3F2] text-[#9F1D2D] line-through decoration-[#B42318]/40')}><DiffValue v={r.b} /></span>
          <span className={clsx('px-3 py-2 break-words', !r.same && 'bg-[#ECFDF3] text-[#0A5A39] font-medium')}><DiffValue v={r.a} /></span>
        </div>
      ))}
    </div>
  )
}

function DiffValue({ v }: { v: Json | undefined }) {
  const s = show(v)
  return <>{s.length > 220 ? `${s.slice(0, 220)}…` : s}</>
}

/* ---------------------------------------------------------------- Concept detail */

function Section({ icon: Icon, title, color, children }: { icon: LucideIcon; title: string; color: string; children: ReactNode }) {
  return (
    <section className="mt-5">
      <h3 className="mb-2 flex items-center gap-2 text-[15px]"><Icon className="size-4" style={{ color }} aria-hidden />{title}</h3>
      {children}
    </section>
  )
}

function Facts({ items }: { items: [string, ReactNode][] }) {
  const shown = items.filter(([, v]) => v !== null && v !== undefined && v !== '' && v !== false)
  if (!shown.length) return null
  return (
    <div className="mt-3 flex flex-wrap gap-2">
      {shown.map(([label, v]) => (
        <span key={label} className="inline-flex items-center gap-1.5 rounded-lg bg-mist px-3 py-1.5 text-[13px]"><span className="text-text3">{label}</span><b>{v === true ? 'Yes' : v}</b></span>
      ))}
    </div>
  )
}

const sexLabel = (s: Json | undefined) => (s === 'female' ? '♀ Female' : s === 'male' ? '♂ Male' : 'All')
function ageLabel(lo: number | null, hi: number | null) {
  if (lo == null && hi == null) return 'Any age'
  if (lo != null && hi != null) return `${lo}–${hi} y`
  return lo != null ? `${lo}+ y` : `< ${hi} y`
}

/** A small bar: the normal range in green, critical limits in red, on a shared scale. */
export function RangeBar({ low, high, critLow, critHigh, unit, color = '#17A05D' }: { low: number | null; high: number | null; critLow?: number | null; critHigh?: number | null; unit?: string | null; color?: string }) {
  const pts = [low, high, critLow, critHigh].filter((x): x is number => x != null)
  if (!pts.length) return null
  let min = Math.min(...pts), max = Math.max(...pts)
  const pad = (max - min || Math.abs(max) || 1) * 0.25
  min = Math.max(0, min - pad); max = max + pad
  const pos = (v: number) => `${((v - min) / (max - min)) * 100}%`
  const lo = low ?? min, hi = high ?? max
  return (
    <div className="w-full">
      <div className="relative h-3 rounded-full bg-[#FEF3F2]">
        <div className="absolute inset-y-0 rounded-full bg-[#FEF6E7]" style={{ left: pos(critLow ?? min), right: `calc(100% - ${pos(critHigh ?? max)})` }} />
        <div className="absolute inset-y-0 rounded-full" style={{ left: pos(lo), right: `calc(100% - ${pos(hi)})`, background: color }} />
        {critLow != null && <span className="absolute -top-1 h-5 w-0.5 rounded bg-critical" style={{ left: pos(critLow) }} />}
        {critHigh != null && <span className="absolute -top-1 h-5 w-0.5 rounded bg-critical" style={{ left: pos(critHigh) }} />}
      </div>
      <div className="relative mt-1 h-4 text-[11.5px] font-semibold text-text3">
        {low != null && <span className="absolute -translate-x-1/2" style={{ left: pos(low) }}>{low}</span>}
        {high != null && <span className="absolute -translate-x-1/2" style={{ left: pos(high) }}>{high}</span>}
        {unit && <span className="absolute right-0">{unit}</span>}
      </div>
    </div>
  )
}

function LabTest({ p }: { p: JsonObj }) {
  const ranges = arr(p.ranges).filter(isObj)
  const crit = obj(p.critical)
  const unit = str(p.unit)
  const explain = p.explain
  return (
    <>
      <Facts items={[['Unit', unit], ['Specimen', str(p.specimen)], ['Group', str(p.group)], ['Fasting', p.fasting === true ? <span className="inline-flex items-center gap-1"><Utensils className="size-3.5" />Needed</span> : null]]} />
      {ranges.length > 0 && (
        <Section icon={Ruler} title="Reference ranges" color="#7A5AC8">
          <div className="space-y-3">
            {ranges.map((r, i) => (
              <div key={i} className="grid grid-cols-[110px_1fr] items-center gap-3 rounded-lg border border-line p-3">
                <div className="text-[12.5px] leading-tight"><div className="font-semibold">{sexLabel(r.sex)}</div><div className="text-text3">{ageLabel(num(r.age_min), num(r.age_max))}</div></div>
                <RangeBar low={num(r.low)} high={num(r.high)} critLow={num(crit.low)} critHigh={num(crit.high)} unit={unit} color="#17A05D" />
              </div>
            ))}
          </div>
        </Section>
      )}
      {(num(crit.low) != null || num(crit.high) != null) && (
        <div className="mt-3 inline-flex items-center gap-2 rounded-lg bg-critical-bg px-3 py-1.5 text-[13px] font-semibold text-critical">
          <Siren className="size-4" />Critical {num(crit.low) != null && `< ${num(crit.low)}`}{num(crit.low) != null && num(crit.high) != null && ' · '}{num(crit.high) != null && `> ${num(crit.high)}`} {unit}
        </div>
      )}
      {isObj(explain) && <TriText title="Plain explanation" icon={Languages} color="#7A5AC8" v={explain} />}
    </>
  )
}

function TriText({ title, icon, color, v }: { title: string; icon: LucideIcon; color: string; v: Json | undefined }) {
  const en = tri(v, 'en'), bn = tri(v, 'bn'), hi = tri(v, 'hi')
  if (!en && !bn && !hi) return null
  return (
    <Section icon={icon} title={title} color={color}>
      <div className="space-y-1.5 text-[14px]">
        {en && <p>{en}</p>}
        {bn && <p lang="bn" className="text-text2">{bn}</p>}
        {hi && <p lang="hi" className="text-text2">{hi}</p>}
      </div>
    </Section>
  )
}

function NumberedList({ items, color }: { items: string[]; color: string }) {
  return (
    <ol className="space-y-2">
      {items.map((s, i) => (
        <li key={i} className="flex items-start gap-2.5 text-[14px]">
          <span className="inline-flex size-6 shrink-0 items-center justify-center rounded-full text-[12px] font-semibold text-white" style={{ background: color }}>{i + 1}</span>
          <span className="pt-0.5">{s}</span>
        </li>
      ))}
    </ol>
  )
}

function Exercise({ p, name }: { p: JsonObj; name: string }) {
  const steps = obj(p.steps)
  const en = strs(steps.en).length ? strs(steps.en) : strs(p.steps)
  const lim = obj(p.limits)
  const dose = obj(p.dose)
  return (
    <>
      <div className="mt-3 flex items-center gap-4 rounded-2xl bg-[#E3F9EA] p-3">
        <ExerciseFigure drawing={str(p.drawing_key)} size={120} animate />
        <div className="flex flex-wrap gap-1.5">
          {[str(p.body_region), str(p.category), str(p.position)?.replace(/_/g, ' '), str(p.equipment)].filter(Boolean).map((t) => (
            <span key={t} className="rounded-full bg-white px-2.5 py-1 text-[12.5px] font-semibold text-[#15803D]">{t}</span>
          ))}
          {strs(p.joints_measured).map((j) => <span key={j} className="rounded-full bg-[#22C55E] px-2.5 py-1 text-[12.5px] font-semibold text-white">{j}</span>)}
        </div>
      </div>
      <div className="mt-2"><FigureShare url={libraryGifUrl(str(p.drawing_key))} name={name} /></div>
      <Facts items={[
        ['Dose', num(dose.sets) != null ? `${num(dose.sets)} × ${num(dose.reps) ?? '—'}` : null],
        ['Range', num(lim.angle_min) != null || num(lim.angle_max) != null ? `${num(lim.angle_min) ?? 0}°–${num(lim.angle_max) ?? '—'}°` : null],
        ['Target', num(lim.target) != null ? `${num(lim.target)}°` : null],
        ['Hold', num(lim.hold) != null ? `${num(lim.hold)} s` : null],
        ['Camera', str(p.camera_position)?.replace(/_/g, ' ') ?? null],
      ]} />
      {en.length > 0 && <Section icon={Dumbbell} title="Steps" color="#22C55E"><NumberedList items={en} color="#22C55E" /></Section>}
      {(strs(steps.bn).length > 0 || strs(steps.hi).length > 0) && (
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          {strs(steps.bn).length > 0 && <ol lang="bn" className="list-decimal space-y-1 rounded-xl bg-mist p-3 pl-7 text-[13px] text-text2">{strs(steps.bn).map((s, i) => <li key={i}>{s}</li>)}</ol>}
          {strs(steps.hi).length > 0 && <ol lang="hi" className="list-decimal space-y-1 rounded-xl bg-mist p-3 pl-7 text-[13px] text-text2">{strs(steps.hi).map((s, i) => <li key={i}>{s}</li>)}</ol>}
        </div>
      )}
      <Bullets title="Good for" items={strs(p.indications)} color="#22C55E" />
      <Bullets title="Take care" items={strs(p.precautions)} color="#F59E0B" />
      <Bullets title="Evidence" items={strs(p.evidence)} color="#0EA5E9" />
    </>
  )
}

function Bullets({ title, items, color }: { title: string; items: string[]; color: string }) {
  if (!items.length) return null
  return (
    <div className="mt-4">
      <div className="mb-1.5 text-[13px] font-semibold" style={{ color }}>{title}</div>
      <div className="flex flex-wrap gap-1.5">{items.map((t) => <span key={t} className="rounded-lg px-2.5 py-1 text-[13px]" style={{ background: `${color}18` }}>{t}</span>)}</div>
    </div>
  )
}

function NoteTemplate({ p }: { p: JsonObj }) {
  const sections = arr(p.sections).filter(isObj)
  return (
    <>
      <Facts items={[['Specialty', str(p.specialty)]]} />
      {sections.length > 0 && (
        <Section icon={FileStack} title={`${sections.length} sections`} color="#108A80">
          <div className="space-y-2">
            {sections.map((s, i) => (
              <div key={str(s.key) ?? i} className="rounded-lg border-l-4 border-[#108A80] bg-mist px-3 py-2">
                <div className="font-semibold text-[14px]">{str(s.title) ?? str(s.key)}</div>
                {str(s.guidance) && <div className="text-[13px] text-text2">{str(s.guidance)}</div>}
              </div>
            ))}
          </div>
        </Section>
      )}
    </>
  )
}

function Exam({ p }: { p: JsonObj }) {
  return (
    <>
      <Facts items={[['System', str(p.system)]]} />
      {strs(p.steps).length > 0 && <Section icon={ListChecks} title="Steps" color="#108A80"><NumberedList items={strs(p.steps)} color="#108A80" /></Section>}
      {str(p.normal) && <div className="mt-4 rounded-lg bg-good-bg px-3 py-2 text-[14px] text-good"><b>Normal: </b>{str(p.normal)}</div>}
      <Bullets title="Findings to look for" items={strs(p.findings)} color="#D92D20" />
    </>
  )
}

function Investigation({ p }: { p: JsonObj }) {
  return (
    <>
      <Facts items={[['Modality', str(p.modality)], ['Body site', str(p.body_site)], ['Contrast', p.contrast === true],
        ['Takes', num(p.duration_minutes) != null ? <span className="inline-flex items-center gap-1"><Clock className="size-3.5" />{num(p.duration_minutes)} min</span> : null]]} />
      <TriText title="Preparation" icon={ListChecks} color="#108A80" v={p.preparation} />
    </>
  )
}

function Drug({ p }: { p: JsonObj }) {
  const forms = arr(p.forms).filter(isObj)
  return (
    <>
      <Facts items={[['Generic', str(p.generic_name)], ['NLEM', p.nlem === true], ['WHO EML', p.who_eml === true]]} />
      {forms.length > 0 && (
        <Section icon={Droplet} title="Forms" color="#108A80">
          <div className="grid gap-2 sm:grid-cols-2">
            {forms.map((f, i) => (
              <div key={i} className="rounded-lg border border-line p-3">
                <div className="font-semibold capitalize text-[14px]">{str(f.form)}</div>
                <div className="mt-1 flex flex-wrap gap-1">{strs(f.strengths).map((s) => <span key={s} className="rounded-md bg-[#EBF6F5] px-2 py-0.5 text-[12.5px] font-semibold text-[#0F766E]">{s}</span>)}</div>
              </div>
            ))}
          </div>
        </Section>
      )}
      <Bullets title="Also known as" items={strs(p.aliases)} color="#108A80" />
    </>
  )
}

const AWARE: Record<string, { label: string; hex: string }> = { access: { label: 'Access', hex: '#17A05D' }, watch: { label: 'Watch', hex: '#D48806' }, reserve: { label: 'Reserve', hex: '#D92D20' } }

function Antibiotic({ p }: { p: JsonObj }) {
  const a = AWARE[str(p.aware) ?? '']
  return (
    <>
      {a && <div className="mt-3 inline-flex items-center gap-2 rounded-md border px-2.5 py-1 text-[13px] font-semibold" style={{ borderColor: a.hex, color: a.hex }}>WHO AWaRe · {a.label}</div>}
      <Facts items={[['Class', str(p.drug_class)], ['DDD', num(p.ddd_grams) != null ? `${num(p.ddd_grams)} g` : null]]} />
    </>
  )
}

function Organism({ p }: { p: JsonObj }) {
  const g = str(p.gram)
  return <Facts items={[['Gram', g ? <span className={g === 'positive' ? 'text-[#7C3AED]' : g === 'negative' ? 'text-[#C0262D]' : ''}>{g}</span> : null], ['WHO priority pathogen', p.watchlist === true]]} />
}

function MessageTemplate({ p }: { p: JsonObj }) {
  return (
    <>
      <Facts items={[['Module', str(p.module)]]} />
      <TriText title="Message" icon={Languages} color="#3B5BDB" v={p.body} />
    </>
  )
}

function Term({ p }: { p: JsonObj }) {
  return (
    <>
      <Facts items={[['Category', str(p.category)?.replace(/_/g, ' ') ?? null]]} />
      {(str(p.definition_bn) || str(p.definition_hi)) && (
        <Section icon={Languages} title="In plain words" color="#3A7CC0">
          <div className="space-y-1.5 text-[14px] text-text2">
            {str(p.definition_bn) && <p lang="bn">{str(p.definition_bn)}</p>}
            {str(p.definition_hi) && <p lang="hi">{str(p.definition_hi)}</p>}
          </div>
        </Section>
      )}
    </>
  )
}

export function ConceptHeader({ c }: { c: Concept }) {
  return (
    <div className="flex items-center gap-3">
      <KindBubble kind={c.kind} />
      <div className="min-w-0">
        <div className="truncate text-[17px] font-semibold leading-6">{c.display}</div>
        <div className="flex flex-wrap items-center gap-2 text-[12.5px] text-text3"><KindTag kind={c.kind} /><span className="font-mono">{c.code}</span>{c.version && <span>v{c.version}</span>}</div>
      </div>
    </div>
  )
}

export function ConceptBody({ c }: { c: Concept }) {
  const p = obj(c.properties)
  return (
    <div>
      <LabelsLine labels={c.labels} className="text-[15px]" />
      <div className="mt-3 flex flex-wrap items-center gap-2"><VerifyBadge v={c.verification} /><RefChips refs={c.refs} />
        {c.status === 'retired' && <StatusChip status="critical">Retired</StatusChip>}
      </div>
      {c.definition && <p className="mt-3 rounded-lg bg-cobalt-tint/60 px-3 py-2 text-[14px]">{c.definition}</p>}
      {c.kind === 'lab_test' && <LabTest p={p} />}
      {c.kind === 'exercise' && <Exercise p={p} name={c.display} />}
      {c.kind === 'note_template' && <NoteTemplate p={p} />}
      {c.kind === 'exam' && <Exam p={p} />}
      {c.kind === 'investigation' && <Investigation p={p} />}
      {c.kind === 'drug' && <Drug p={p} />}
      {c.kind === 'antibiotic' && <Antibiotic p={p} />}
      {c.kind === 'organism' && <Organism p={p} />}
      {c.kind === 'message_template' && <MessageTemplate p={p} />}
      {c.kind === 'term' && <Term p={p} />}
      {!!c.synonyms?.length && <Bullets title="Synonyms" items={c.synonyms} color="#475467" />}
      {c.refs?.some((r) => r.official_display) && (
        <Section icon={BookOpen} title="Official names" color="#3B5BDB">
          <div className="space-y-1.5">
            {c.refs.filter((r) => r.official_display).map((r) => (
              <div key={`${r.system}:${r.code}`} className="flex items-center gap-2 text-[13.5px]"><RefChips refs={[r]} /><span className="text-text2">{r.official_display}</span></div>
            ))}
          </div>
        </Section>
      )}
      {!!c.history?.length && (
        <Section icon={Clock} title="Versions" color="#475467">
          <div className="flex flex-wrap gap-1.5">
            {c.history.map((h) => <span key={h.release_id + h.change} className="inline-flex items-center gap-1.5 rounded-md bg-mist px-2 py-0.5 text-[12px] font-medium"><span className="font-mono">v{h.version}</span><ChangeChip change={h.change} /></span>)}
          </div>
        </Section>
      )}
      {c.adoption && (
        <div className="mt-4 flex items-center gap-2 rounded-lg bg-good-bg px-3 py-2 text-[13.5px] text-good">
          <Inbox className="size-4" /><b>In your catalogue</b><span>v{c.adoption.adopted_version ?? '—'}</span>
          {c.adoption.pending_version && <span className="ml-auto font-semibold text-watch">v{c.adoption.pending_version} waiting</span>}
        </div>
      )}
      <div className="mt-5 flex items-center gap-1.5 text-[12.5px] text-text3"><ArrowRight className="size-3.5" />From {sourceMeta(c.source_key).short}</div>
    </div>
  )
}
