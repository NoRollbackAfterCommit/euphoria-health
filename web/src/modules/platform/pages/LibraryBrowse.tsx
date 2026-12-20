import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Plus, Search, SearchX, X } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Async, Button, Card, clsx, EmptyState, PageTitle, StickyBar } from '../../../components/ui'
import { post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { LIB, useConcept, useDebounced, useSearch, useUpdates } from '../library/api'
import { KIND_ORDER, kindMeta, type Concept } from '../library/lib'
import { ConceptBody, ConceptHeader, Drawer, KindBubble, LabelsLine, LibraryNav, RefChips, VerifyBadge } from '../library/parts'

type AdoptResult = { adopted?: number; items?: { status: string; message?: string }[] }

export function LibraryBrowse() {
  const qc = useQueryClient()
  const { can } = useAuth()
  const [sp, setSp] = useSearchParams()
  const [text, setText] = useState(sp.get('q') ?? '')
  const kind = sp.get('kind') ?? ''
  const q = useDebounced(text.trim(), 300)
  const res = useSearch(q, kind, 60)
  const updates = useUpdates()
  const [openId, setOpenId] = useState<string | null>(null)
  const [picked, setPicked] = useState<Map<string, Concept>>(new Map())
  const [done, setDone] = useState<string | null>(null)
  const canEdit = can('platform', 'edit')

  const setKind = (k: string) => { const n = new URLSearchParams(sp); if (k) n.set('kind', k); else n.delete('kind'); setSp(n, { replace: true }) }
  const toggle = (c: Concept) => setPicked((m) => { const n = new Map(m); if (n.has(c.id)) n.delete(c.id); else n.set(c.id, c); return n })
  const adopt = useMutation({
    mutationFn: (ids: string[]) => post<AdoptResult>('/library/adopt', { concept_ids: ids }),
    onSuccess: (r, ids) => {
      const other = (r?.items ?? []).filter((x) => x.status !== 'adopted')
      setDone(`${r?.adopted ?? ids.length} added to your catalogue${other.length ? ` · ${other.length} skipped (${[...new Set(other.map((x) => x.status.replace(/_/g, ' ')))].join(', ')})` : ''}`)
      setPicked(new Map()); qc.invalidateQueries({ queryKey: [...LIB] })
    },
  })

  return (
    <div className="space-y-5">
      <PageTitle title="Browse the library" subtitle="Tests, exercises, templates, medicines and terms" />
      <LibraryNav updates={updates.data?.length} />
      <Card className="p-4">
        <div className="flex items-center gap-3 rounded-lg border-2 border-cobalt/20 bg-white px-4 focus-within:border-cobalt">
          <Search className="size-5 text-cobalt" />
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Search · খুঁজুন · खोजें" aria-label="Search the library"
            className="h-12 flex-1 bg-transparent text-[16px] outline-none" autoFocus />
          {text && <button type="button" aria-label="Clear" onClick={() => setText('')} className="text-text3 hover:text-midnight"><X className="size-4" /></button>}
        </div>
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Kind">
          <KindFilter on={!kind} label="All" hex="#0E1633" onClick={() => setKind('')} />
          {KIND_ORDER.map((k) => { const m = kindMeta(k); return <KindFilter key={k} on={kind === k} label={m.plural} hex={m.hex} icon={m.icon} onClick={() => setKind(kind === k ? '' : k)} /> })}
        </div>
      </Card>
      {done && <div className="flex items-center gap-2 rounded-lg bg-good-bg px-4 py-3 text-[14px] font-semibold text-good"><CheckCircle2 className="size-5" />{done}
        <button type="button" className="ml-auto" aria-label="Dismiss" onClick={() => setDone(null)}><X className="size-4" /></button></div>}

      <Async q={res}>{(items) => items.length === 0 ? (
        <Card><EmptyState icon={SearchX} title="Nothing found" hint="Try another word, or English, Bengali or Hindi." /></Card>
      ) : (
        <div className={clsx('grid gap-3 md:grid-cols-2 xl:grid-cols-3', res.isFetching && 'opacity-70')} data-testid="library-results">
          {items.map((c) => (
            <ResultCard key={c.id} c={c} picked={picked.has(c.id)} canPick={canEdit && (c.adoptable ?? kindMeta(c.kind).adoptable) && !c.adopted}
              onPick={() => toggle(c)} onOpen={() => setOpenId(c.id)} />
          ))}
        </div>
      )}</Async>

      {picked.size > 0 && (
        <StickyBar>
          <div className="flex -space-x-2">{[...picked.values()].slice(0, 5).map((c) => <span key={c.id} className="rounded-lg ring-2 ring-white"><KindBubble kind={c.kind} size={32} /></span>)}</div>
          <span className="flex-1 text-[14px]"><b>{picked.size}</b> selected</span>
          {adopt.error && <span className="text-[13px] text-critical">{adopt.error.message}</span>}
          <Button variant="secondary" onClick={() => setPicked(new Map())}>Clear</Button>
          <Button icon={Plus} loading={adopt.isPending} onClick={() => adopt.mutate([...picked.keys()])}>Add to my catalogue</Button>
        </StickyBar>
      )}

      <ConceptDrawer id={openId} onClose={() => setOpenId(null)} canEdit={canEdit}
        adopting={adopt.isPending} onAdopt={(id) => adopt.mutate([id], { onSuccess: () => setOpenId(null) })} />
    </div>
  )
}

function KindFilter({ on, label, hex, icon: Icon, onClick }: { on: boolean; label: string; hex: string; icon?: typeof Search; onClick: () => void }) {
  return (
    <button type="button" aria-pressed={on} onClick={onClick}
      className={clsx('inline-flex h-8 items-center gap-1.5 rounded-lg border px-2.5 text-[13px] font-medium transition-colors cursor-pointer',
        on ? 'border-[#b8c3fb] bg-cobalt-tint text-cobalt-text' : 'border-line bg-white text-text2 hover:border-strong-line hover:text-midnight')}>
      {Icon && <Icon className="size-3.5" style={on ? undefined : { color: hex }} strokeWidth={2} aria-hidden />}{label}
    </button>
  )
}

function ResultCard({ c, picked, canPick, onPick, onOpen }: { c: Concept; picked: boolean; canPick: boolean; onPick: () => void; onOpen: () => void }) {
  const m = kindMeta(c.kind)
  return (
    <Card data-testid="library-result" className={clsx('flex cursor-pointer gap-3 p-3.5 transition hover:border-strong-line', picked && 'ring-2')}
      style={picked ? { boxShadow: `0 0 0 2px ${m.hex}` } : undefined} onClick={onOpen}>
      <KindBubble kind={c.kind} />
      <div className="min-w-0 flex-1">
        <div className="flex items-start gap-2">
          <div className="min-w-0 flex-1 truncate font-semibold text-[15px]">{c.display}</div>
          {canPick && (
            <input type="checkbox" aria-label={`Select ${c.display}`} checked={picked} onClick={(e) => e.stopPropagation()} onChange={onPick}
              className="mt-0.5 size-4.5 shrink-0 cursor-pointer" style={{ accentColor: m.hex }} />
          )}
          {c.adopted && <span title="In your catalogue" className="inline-flex shrink-0 items-center gap-1 rounded-md bg-good-bg px-2 py-0.5 text-[11.5px] font-semibold text-good"><CheckCircle2 className="size-3" />In use</span>}
        </div>
        <LabelsLine labels={c.labels} className="mt-0.5 !text-[13px]" />
        {c.definition && <p className="mt-1 line-clamp-2 text-[12.5px] text-text3">{c.definition}</p>}
        <div className="mt-2 flex flex-wrap items-center gap-1.5"><VerifyBadge v={c.verification} /><RefChips refs={c.refs?.slice(0, 3)} /></div>
      </div>
    </Card>
  )
}

function ConceptDrawer({ id, onClose, canEdit, adopting, onAdopt }: { id: string | null; onClose: () => void; canEdit: boolean; adopting: boolean; onAdopt: (id: string) => void }) {
  const q = useConcept(id)
  const c = q.data
  return (
    <Drawer open={!!id} onClose={onClose} title={c ? <ConceptHeader c={c} /> : <span className="text-[15px] font-semibold">Library item</span>}
      footer={c && canEdit && (c.adoptable ?? kindMeta(c.kind).adoptable) && (c.adopted || c.adoption
        ? <span className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-good"><CheckCircle2 className="size-4" />In your catalogue</span>
        : <Button icon={Plus} loading={adopting} onClick={() => onAdopt(c.id)}>Add to my catalogue</Button>)}>
      <Async q={q}>{(d) => <ConceptBody c={d} />}</Async>
    </Drawer>
  )
}
