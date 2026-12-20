import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, CheckCheck, CheckCircle2 } from 'lucide-react'
import { useState } from 'react'
import { Async, Button, Card, EmptyState, PageTitle, StatusChip } from '../../../components/ui'
import { post } from '../../../lib/api'
import { useAuth } from '../../../lib/auth'
import { LIB, useUpdates } from '../library/api'
import { kindMeta, sourceMeta, type Update } from '../library/lib'
import { DiffTable, KindBubble, KindTag, LibraryNav } from '../library/parts'

const TABLE: Record<string, string> = {
  'reports.lab_test': 'Lab tests', 'physio.exercise': 'Exercise library', 'scribe.note_template': 'Note templates', 'scribe.formulary_item': 'Formulary',
  'infection.organism': 'Organisms', 'infection.antibiotic': 'Antibiotics', 'core.template': 'Message templates',
}

export function LibraryUpdates() {
  const qc = useQueryClient()
  const { can } = useAuth()
  const q = useUpdates()
  const [kind, setKind] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const refresh = () => qc.invalidateQueries({ queryKey: [...LIB] })
  const accept = useMutation({ mutationFn: (id: string) => post(`/library/updates/${id}/accept`), onSuccess: refresh, onError: (e) => setErr(e.message) })
  const acceptAll = useMutation({
    mutationFn: async (ids: string[]) => { for (const id of ids) await post(`/library/updates/${id}/accept`) },
    onSettled: refresh, onError: (e) => setErr(e.message),
  })
  const rows = q.data ?? []
  const kinds = [...new Set(rows.map((u) => u.kind))]
  const shown = kind ? rows.filter((u) => u.kind === kind) : rows
  const canEdit = can('platform', 'edit')

  return (
    <div className="space-y-5">
      <PageTitle title="Catalogue updates" subtitle="Items you use that have a newer library version"
        actions={canEdit && shown.length > 1 && <Button icon={CheckCheck} loading={acceptAll.isPending} onClick={() => acceptAll.mutate(shown.map((u) => u.id))}>Accept all {shown.length}</Button>} />
      <LibraryNav updates={rows.length} />
      {kinds.length > 1 && (
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => setKind('')} className={`h-8 rounded-full border px-3 text-[13px] font-semibold ${kind ? 'border-line bg-white text-text2' : 'border-transparent bg-cobalt text-white'}`}>All {rows.length}</button>
          {kinds.map((k) => {
            const m = kindMeta(k)
            const on = kind === k
            return (
              <button key={k} type="button" onClick={() => setKind(on ? '' : k)} className="inline-flex h-8 items-center gap-1.5 rounded-md border px-2 text-[13px] font-semibold"
                style={on ? { background: m.hex, color: '#fff', borderColor: 'transparent' } : { borderColor: '#E4E7EC', color: m.hex }}>
                <m.icon className="size-3.5" />{m.plural} {rows.filter((u) => u.kind === k).length}
              </button>
            )
          })}
        </div>
      )}
      {err && <p className="rounded-lg bg-critical-bg px-3 py-2 text-[14px] text-critical">{err}</p>}
      <Async q={q}>{() => shown.length === 0 ? (
        <Card><EmptyState icon={CheckCircle2} color="physio" title="All up to date" hint="Everything your hospital uses is on its latest library version." /></Card>
      ) : (
        <div className="space-y-4" data-testid="update-list">
          {shown.map((u) => <UpdateCard key={u.id} u={u} canEdit={canEdit} busy={accept.isPending && accept.variables === u.id} onAccept={() => { setErr(null); accept.mutate(u.id) }} />)}
        </div>
      )}</Async>
    </div>
  )
}

function UpdateCard({ u, canEdit, busy, onAccept }: { u: Update; canEdit: boolean; busy: boolean; onAccept: () => void }) {
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-center gap-3">
        <KindBubble kind={u.kind} />
        <div className="min-w-0 flex-1">
          <div className="truncate text-[15px] font-semibold">{u.display}</div>
          <div className="flex flex-wrap items-center gap-2 text-[12.5px] text-text3">
            <KindTag kind={u.kind} /><span className="font-mono">{u.code}</span>
            {u.target_table && <span>in {TABLE[u.target_table] ?? u.target_table}</span>}
            {u.source_key && <span>· {sourceMeta(u.source_key).short}</span>}
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-md bg-mist px-2 py-1 text-[13px] font-semibold">
          <span className="text-text3">v{u.adopted_version ?? '—'}</span><ArrowRight className="size-3.5 text-[#B5527A]" /><span className="text-[#8E3A5C]">v{u.pending_version ?? 'new'}</span>
        </span>
        {(u.status === 'retired' || u.after?.status === 'retired') && <StatusChip status="critical">Retired in library</StatusChip>}
        {canEdit && <Button size="sm" variant="success" icon={CheckCircle2} loading={busy} onClick={onAccept}>Accept</Button>}
      </div>
      <div className="mt-3"><DiffTable before={u.before} after={u.after} /></div>
    </Card>
  )
}
