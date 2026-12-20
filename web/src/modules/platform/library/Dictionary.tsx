/** Medical dictionary quick search: a command palette opened with Ctrl+K (⌘K) or the header button, from any page. */
import { BookA, CornerDownLeft, Loader2, Search, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { clsx } from '../../../components/ui'
import { useAuth } from '../../../lib/auth'
import { useDebounced, useSearch } from './api'
import { obj, str, type Concept } from './lib'
import { LabelsLine, RefChips } from './parts'

export function DictionaryButton() {
  const { me } = useAuth()
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setOpen((o) => !o) }
    }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [])
  if (me && me.kind !== 'staff') return null
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} title="Medical dictionary (Ctrl+K)" aria-label="Medical dictionary"
        className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-line bg-white px-2.5 text-[13px] font-medium text-text2 hover:bg-subtle hover:text-midnight cursor-pointer">
        <BookA className="size-4" strokeWidth={1.9} /><span className="hidden xl:inline">Dictionary</span>
        <kbd className="hidden rounded border border-line bg-subtle px-1 font-sans text-[11px] font-medium text-text3 xl:inline">Ctrl K</kbd>
      </button>
      {open && <Palette onClose={() => setOpen(false)} />}
    </>
  )
}

function Palette({ onClose }: { onClose: () => void }) {
  const nav = useNavigate()
  const { can } = useAuth()
  const input = useRef<HTMLInputElement>(null)
  const [text, setText] = useState('')
  const [sel, setSel] = useState(0)
  const q = useDebounced(text.trim(), 200)
  const res = useSearch(q, 'term', 12, q.length > 0)
  const items = q ? res.data ?? [] : []
  const cur: Concept | undefined = items[Math.min(sel, items.length - 1)]

  useEffect(() => { input.current?.focus() }, [])
  const key = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') onClose()
    else if (e.key === 'ArrowDown') { e.preventDefault(); setSel((s) => Math.min(s + 1, items.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setSel((s) => Math.max(s - 1, 0)) }
    else if (e.key === 'Enter' && cur && can('platform')) { onClose(); nav(`/admin/library/browse?kind=term&q=${encodeURIComponent(cur.display)}`) }
  }
  const p = obj(cur?.properties)

  return (
    <div className="fixed inset-0 z-[60] flex items-start justify-center bg-[#0e1633]/40 p-4 pt-[12vh] animate-fade" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-label="Medical dictionary" className="w-full max-w-2xl overflow-hidden rounded-lg border border-line bg-white shadow-[var(--shadow-overlay)]" onClick={(e) => e.stopPropagation()} onKeyDown={key}>
        <div className="flex items-center gap-3 border-b border-line px-4">
          <BookA className="size-5 shrink-0 text-text3" aria-hidden />
          <input ref={input} value={text} onChange={(e) => { setText(e.target.value); setSel(0) }} placeholder="Look up a term · শব্দ · शब्द"
            aria-label="Dictionary search" className="h-13 flex-1 bg-transparent text-[15px] outline-none placeholder:text-[#98a2b3]" />
          {res.isFetching && <Loader2 className="size-4 animate-spin text-text3" />}
          <button type="button" aria-label="Close" onClick={onClose} className="rounded-lg p-1.5 text-text3 hover:bg-mist"><X className="size-4" /></button>
        </div>
        {!q ? (
          <div className="flex items-center gap-2 px-5 py-6 text-[14px] text-text3"><Search className="size-4" />English, বাংলা or हिंदी</div>
        ) : res.error ? (
          <p className="px-5 py-6 text-[14px] text-critical">{res.error.message}</p>
        ) : items.length === 0 && !res.isFetching ? (
          <p className="px-5 py-6 text-[14px] text-text3">No term found</p>
        ) : (
          <div className="grid max-h-[60vh] md:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
            <ul className="overflow-y-auto border-r border-line p-2" data-testid="dictionary-results">
              {items.map((c, i) => (
                <li key={c.id}>
                  <button type="button" onMouseEnter={() => setSel(i)} onClick={() => setSel(i)}
                    className={clsx('w-full rounded-md px-3 py-2 text-left transition-colors cursor-pointer', i === sel ? 'bg-cobalt-tint' : 'hover:bg-subtle')}>
                    <div className="truncate font-semibold text-[14px]">{c.display}</div>
                    <LabelsLine labels={c.labels} className="!text-[12.5px]" />
                  </button>
                </li>
              ))}
            </ul>
            {cur && (
              <div className="overflow-y-auto p-5" data-testid="dictionary-detail">
                <div className="text-[18px] font-semibold leading-7">{cur.display}</div>
                {str(p.category) && <span className="mt-1 inline-block rounded-md border border-line bg-subtle px-2 py-0.5 text-[12px] font-medium capitalize text-text2">{str(p.category)?.replace(/_/g, ' ')}</span>}
                {cur.definition && <p className="mt-3 text-[14px] leading-6">{cur.definition}</p>}
                <div className="mt-3 space-y-2">
                  {(cur.labels?.bn || str(p.definition_bn)) && (
                    <div lang="bn" className="rounded-lg border border-line bg-subtle px-3 py-2 text-[14px]"><b>{cur.labels?.bn}</b>{str(p.definition_bn) && <p className="text-text2">{str(p.definition_bn)}</p>}</div>
                  )}
                  {(cur.labels?.hi || str(p.definition_hi)) && (
                    <div lang="hi" className="rounded-lg border border-line bg-subtle px-3 py-2 text-[14px]"><b>{cur.labels?.hi}</b>{str(p.definition_hi) && <p className="text-text2">{str(p.definition_hi)}</p>}</div>
                  )}
                </div>
                {!!cur.synonyms?.length && <p className="mt-3 text-[12.5px] text-text3">Also: {cur.synonyms.join(', ')}</p>}
                <div className="mt-3"><RefChips refs={cur.refs} /></div>
              </div>
            )}
          </div>
        )}
        <div className="flex items-center gap-3 border-t border-line bg-subtle px-4 py-2 text-[12px] text-text3">
          <span className="inline-flex items-center gap-1"><kbd className="rounded border border-line bg-white px-1 font-sans font-medium">↑↓</kbd>move</span>
          {can('platform') && <span className="inline-flex items-center gap-1"><CornerDownLeft className="size-3.5" />open in library</span>}
          <span className="ml-auto">MeSH · WHO · Euphoria</span>
        </div>
      </div>
    </div>
  )
}
