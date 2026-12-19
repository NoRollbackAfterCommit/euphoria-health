import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Bot, ChevronDown, Cog, Download, ExternalLink, FileSearch, History, Search, User } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Avatar, Button, Card, EmptyState, ErrorState, Loading, PageTitle, Panel, Select, StatTile, StatusChip, clsx } from '../../../components/ui'
import { BarsChart } from '../../../components/charts'
import { api, tokenStore } from '../../../lib/api'
import { fmtDateTime } from '../../../lib/format'
import { ModuleIcon, Segment, asModule, moduleName } from '../lib'

type Entry = {
  id: number; occurred_at: string; user_name: string | null; module: string; action: string; subject_table: string | null; subject_id: string | null
  before: Record<string, unknown> | null; after: Record<string, unknown> | null; ip: string | null; actor: 'person' | 'ai' | 'system'; failed: boolean
}
type Page = { total: number; items: Entry[]; has_more: boolean; by_actor: Record<string, number> }
type Facets = { users: { id: string; full_name: string }[]; modules: string[]; actions: string[]; per_day: { day: string; person: number; ai: number; system: number }[] }

const WHEN: Record<string, number | null> = { today: 1, week: 7, month: 30, all: null }

export function Audit() {
  const [params] = useSearchParams()
  const [when, setWhen] = useState('week')
  const [who, setWho] = useState('')
  const [module, setModule] = useState('')
  const [action, setAction] = useState(params.get('action') ?? '')
  const [actor, setActor] = useState<'' | 'person' | 'ai' | 'system'>('')
  const [search, setSearch] = useState('')
  const [openId, setOpen] = useState<number | null>(null)

  const [now] = useState(Date.now)
  const since = useMemo(() => {
    const days = WHEN[when]
    if (!days) return null
    const d = when === 'today' ? new Date(new Date(now).setHours(0, 0, 0, 0)) : new Date(now - days * 864e5)
    return d.toISOString()
  }, [when, now])
  const qs = new URLSearchParams()
  if (since) qs.set('since', since)
  if (who) qs.set('user_id', who)
  if (module) qs.set('module', module)
  if (action) qs.set('action', action)
  if (actor) qs.set('actor', actor)
  if (search) qs.set('search', search)

  const facets = useQuery({ queryKey: ['platform', 'audit-facets'], queryFn: () => api<Facets>('/platform/audit/facets') })
  const log = useInfiniteQuery({
    queryKey: ['platform', 'audit', qs.toString()],
    queryFn: ({ pageParam }) => api<Page>(`/platform/audit?limit=25&${qs}${pageParam ? `&before_id=${pageParam}` : ''}`),
    initialPageParam: 0 as number,
    getNextPageParam: (last) => (last.has_more ? last.items[last.items.length - 1].id : undefined),
  })
  const first = log.data?.pages[0]
  const rows = log.data?.pages.flatMap((p) => p.items) ?? []
  const open = openId ?? rows.find((r) => r.before && r.after)?.id ?? null

  async function download() {
    const res = await fetch(`/api/platform/audit.csv?${qs}`, { headers: { Authorization: `Bearer ${tokenStore.get()}` } })
    const url = URL.createObjectURL(await res.blob())
    Object.assign(document.createElement('a'), { href: url, download: 'audit-log.csv' }).click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-5">
      <PageTitle title="Audit log" subtitle="Read-only record of every change" actions={<Button variant="secondary" icon={Download} onClick={download}>Download this view</Button>} />
      <div className="grid gap-4 xl:grid-cols-[repeat(3,minmax(0,1fr))_minmax(0,1.4fr)]">
        <StatTile icon={User} label="By people" value={first?.by_actor.person ?? '…'} onClick={() => setActor(actor === 'person' ? '' : 'person')} />
        <StatTile icon={Bot} label="By local AI" value={first?.by_actor.ai ?? 0} color="scribe" onClick={() => setActor(actor === 'ai' ? '' : 'ai')} />
        <StatTile icon={Cog} label="By the system" value={first?.by_actor.system ?? 0} color="reports" onClick={() => setActor(actor === 'system' ? '' : 'system')} />
        <Card className="px-3 pt-2">
          {facets.data && <BarsChart height={96} x="day" stacked data={facets.data.per_day}
            series={[{ key: 'person', label: 'People', color: '#2545F5' }, { key: 'ai', label: 'Local AI', color: '#14B8A6' }, { key: 'system', label: 'System', color: '#8B5CF6' }]} />}
        </Card>
      </div>

      <Card className="flex flex-wrap items-center gap-2 p-3">
        <Select value={when} onChange={(e) => setWhen(e.target.value)} className="!w-36"><option value="today">Today</option><option value="week">7 days</option><option value="month">30 days</option><option value="all">All time</option></Select>
        <Select value={who} onChange={(e) => setWho(e.target.value)} className="!w-48"><option value="">Anyone</option>{facets.data?.users.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</Select>
        <Select value={action} onChange={(e) => setAction(e.target.value)} className="!w-40"><option value="">Any change</option>{facets.data?.actions.map((a) => <option key={a} value={a}>{a.replace(/_/g, ' ')}</option>)}</Select>
        <Segment value={actor} onChange={setActor} items={[{ value: '', label: 'All' }, { value: 'person', label: 'People' }, { value: 'ai', label: 'AI' }, { value: 'system', label: 'System' }]} />
        <div className="flex h-10 flex-1 items-center gap-2 rounded-xl bg-mist px-3 min-w-48"><Search className="size-4 text-text3" />
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Patient, record or word" className="flex-1 bg-transparent text-[14px] outline-none" /></div>
        <div className="flex w-full flex-wrap gap-1.5">
          <button onClick={() => setModule('')} className={clsx('h-8 rounded-full px-3 text-[13px] font-semibold cursor-pointer', module ? 'bg-mist text-text2' : 'bg-midnight text-white')}>All modules</button>
          {facets.data?.modules.map((m) => (
            <button key={m} onClick={() => setModule(module === m ? '' : m)} className={clsx('inline-flex h-8 items-center gap-1.5 rounded-full pl-1 pr-3 text-[13px] font-semibold cursor-pointer border', module === m ? 'border-cobalt bg-cobalt-tint text-cobalt-text' : 'border-line bg-white text-text2')}>
              <ModuleIcon module={m} size={24} />{moduleName[asModule(m)]}
            </button>
          ))}
        </div>
      </Card>

      <Panel title={first ? `${first.total} entries` : 'Entries'} icon={History}>
        {log.isLoading ? <Loading /> : log.error ? <ErrorState error={log.error} retry={() => log.refetch()} /> : rows.length === 0 ? <EmptyState icon={FileSearch} title="No entries match" hint="Try a wider time or fewer filters." /> : (
          <div className="divide-y divide-line">
            {rows.map((r) => <Row key={r.id} r={r} open={open === r.id} onToggle={() => setOpen(open === r.id ? -1 : r.id)} />)}
          </div>
        )}
        {log.hasNextPage && <div className="mt-4 text-center"><Button variant="secondary" loading={log.isFetchingNextPage} onClick={() => log.fetchNextPage()}>Show older entries</Button></div>}
      </Panel>
    </div>
  )
}

function ActorBadge({ r }: { r: Entry }) {
  if (r.actor === 'person') return <Avatar name={r.user_name ?? '?'} size={34} />
  return <span className={clsx('inline-flex size-[34px] items-center justify-center rounded-full text-white', r.actor === 'ai' ? 'bg-gradient-to-br from-[#14B8A6] to-[#0EA5E9]' : 'bg-gradient-to-br from-[#8B5CF6] to-[#6366F1]')}>
    {r.actor === 'ai' ? <Bot className="size-4" /> : <Cog className="size-4" />}</span>
}

const cap = (x: string) => x.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())
const label = (a: string) => {
  const [ns, verb = ''] = a.split('.')
  if (['ai', 'auth', 'system', 'settings'].includes(ns)) return cap(verb || ns)
  if (verb === 'failed') return `${cap(ns)} failed`
  return `${cap(verb)} ${ns.replace(/_/g, ' ')}`
}

function Row({ r, open, onToggle }: { r: Entry; open: boolean; onToggle: () => void }) {
  const keys = Array.from(new Set([...Object.keys(r.before ?? {}), ...Object.keys(r.after ?? {})])).filter((k) => !['reason', 'source'].includes(k))
  const reason = (r.after?.reason ?? r.after?.note) as string | undefined
  const source = r.after?.source as string | undefined
  return (
    <div className={clsx('py-2.5', open && 'bg-mist/60 -mx-5 px-5')}>
      <button onClick={onToggle} className="flex w-full cursor-pointer items-center gap-3 text-left">
        <ActorBadge r={r} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2"><b className="text-[14.5px]">{label(r.action)}</b>{r.failed && <StatusChip status="critical">Failed</StatusChip>}
            {r.actor === 'ai' && <span className="rounded-full bg-[#e0fbff] px-2 py-0.5 text-[11.5px] font-semibold text-[#0b7285]">Local AI</span>}</div>
          <div className="truncate text-[13px] text-text3">{r.user_name ?? 'System'} · {fmtDateTime(r.occurred_at)}</div>
        </div>
        <ModuleIcon module={r.module} size={30} solid={false} />
        <ChevronDown className={clsx('size-4 text-text3 transition', open && 'rotate-180')} />
      </button>
      {open && (
        <div className="mt-3 ml-12 space-y-3">
          {keys.length > 0 && (
            <div className="overflow-hidden rounded-xl border border-line bg-white">
              {keys.map((k) => (
                <div key={k} className="grid grid-cols-[150px_1fr_1fr] gap-3 border-b border-line px-3 py-2 text-[13px] last:border-0">
                  <span className="text-text3">{k.replace(/_/g, ' ')}</span>
                  <span className="truncate rounded-md bg-critical-bg px-2 text-critical line-through decoration-1">{fmt(r.before?.[k])}</span>
                  <span className="truncate rounded-md bg-good-bg px-2 font-semibold text-good">{fmt(r.after?.[k])}</span>
                </div>
              ))}
            </div>
          )}
          <div className="flex flex-wrap items-center gap-2 text-[13px]">
            {source && <span className="inline-flex h-6 items-center gap-1 rounded-md bg-cobalt-tint px-2 font-semibold text-cobalt-text"><FileSearch className="size-3.5" />{source}</span>}
            {reason && <span className="rounded-md bg-watch-bg px-2 py-0.5 text-watch">“{reason}”</span>}
            {r.ip && <span className="text-text3">From {r.ip}</span>}
            {r.subject_table && <span className="inline-flex items-center gap-1 text-cobalt-text font-semibold"><ExternalLink className="size-3.5" />{r.subject_table.split('.')[1]?.replace(/_/g, ' ')}</span>}
          </div>
        </div>
      )}
    </div>
  )
}

const fmt = (v: unknown) => (v == null ? '—' : typeof v === 'object' ? (Array.isArray(v) ? v.join(', ') || '—' : JSON.stringify(v)) : String(v))
