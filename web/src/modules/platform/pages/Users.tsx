import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ban, Check, Eye, History, Pencil, PlayCircle, Search, ShieldCheck, UserPlus, Users as UsersIcon, UserX, Mail, PauseCircle } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Async, Avatar, Button, Card, Chip, DataTable, EmptyState, Field, Input, Modal, PageTitle, Panel, StatTile, StatusChip,
} from '../../../components/ui'
import { api, patch, post, put } from '../../../lib/api'
import { ago } from '../../../lib/format'
import type { ModuleKey } from '../../types'
import { ModuleIcon, Segment } from '../lib'

type Person = {
  id: string; full_name: string; phone: string | null; email: string | null; status: 'active' | 'invited' | 'suspended'
  last_sign_in_at: string | null; roles: { key: string; name: string }[]; needs_role: boolean
}
type Role = { id: string; key: string; name: string; members: number; access: Record<ModuleKey, 'none' | 'view' | 'approve'> }
type Level = 'none' | 'view' | 'approve'
type StatusF = 'all' | 'active' | 'invited' | 'suspended'

const stateChip = (s: Person['status']) =>
  s === 'active' ? <StatusChip status="good">Active</StatusChip> : s === 'invited' ? <StatusChip status="info" icon={Mail}>Invited</StatusChip> : <StatusChip status="neutral" icon={PauseCircle}>Paused</StatusChip>

export function Users() {
  const [status, setStatus] = useState<StatusF>('all')
  const [search, setSearch] = useState('')
  const [edit, setEdit] = useState<Person | 'new' | null>(null)
  const people = useQuery({ queryKey: ['platform', 'users', status, search], queryFn: () => api<{ counts: Record<string, number>; items: Person[] }>(`/platform/users?status=${status}&search=${encodeURIComponent(search)}`) })
  const roles = useQuery({ queryKey: ['platform', 'roles'], queryFn: () => api<{ modules: { key: ModuleKey; name: string }[]; items: Role[] }>('/platform/roles') })
  const c = people.data?.counts ?? {}

  return (
    <div className="space-y-5">
      <PageTitle title="Users and roles" subtitle="Who can sign in, and what each role may do" actions={<Button icon={UserPlus} onClick={() => setEdit('new')}>Add a person</Button>} />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile icon={UsersIcon} label="All people" value={c.all ?? '…'} onClick={() => setStatus('all')} />
        <StatTile icon={Check} label="Active" value={c.active ?? 0} color="physio" onClick={() => setStatus('active')} />
        <StatTile icon={Mail} label="Invited" value={c.invited ?? 0} color="eldercare" onClick={() => setStatus('invited')} />
        <StatTile icon={Ban} label="Paused" value={c.suspended ?? 0} color="claims" onClick={() => setStatus('suspended')} />
      </div>
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_420px]">
        <Card className="p-4">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            {(['all', 'active', 'invited', 'suspended'] as StatusF[]).map((s) => (
              <Chip key={s} active={status === s} onClick={() => setStatus(s)}>{s === 'suspended' ? 'Paused' : s[0].toUpperCase() + s.slice(1)}</Chip>
            ))}
            <div className="ml-auto flex h-9 items-center gap-2 rounded-xl bg-mist px-3"><Search className="size-4 text-text3" />
              <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Find a person" className="w-40 bg-transparent text-[14px] outline-none" /></div>
          </div>
          <Async q={people}>{(d) => (
            <DataTable rows={d.items} rowKey={(r) => r.id} onRowClick={(r) => setEdit(r)}
              empty={<EmptyState icon={UserX} title="No one found" />}
              columns={[
                { key: 'p', header: 'Person', render: (r) => <div className="flex items-center gap-2.5"><Avatar name={r.full_name} size={34} /><div className="leading-tight"><div className="font-semibold">{r.full_name}</div><div className="text-[12.5px] text-text3">{r.phone ?? r.email}</div></div></div> },
                { key: 'r', header: 'Role', render: (r) => r.needs_role ? <StatusChip status="watch">Needs a role</StatusChip> : (
                  <div className="flex flex-wrap gap-1">{r.roles.slice(0, 2).map((x) => <span key={x.key} className="rounded-full bg-cobalt-tint px-2 py-0.5 text-[12px] font-semibold text-cobalt-text">{x.name}</span>)}
                    {r.roles.length > 2 && <span className="rounded-full bg-mist px-2 py-0.5 text-[12px] font-semibold text-text2">+{r.roles.length - 2}</span>}</div>) },
                { key: 'l', header: 'Last seen', className: 'whitespace-nowrap', render: (r) => <span className="text-[13px] text-text2">{r.last_sign_in_at ? ago(r.last_sign_in_at) : 'Not yet'}</span> },
                { key: 's', header: 'State', render: (r) => stateChip(r.status) },
                { key: 'e', header: '', render: (r) => <Button size="sm" variant="ghost" icon={r.needs_role ? ShieldCheck : Pencil} className="whitespace-nowrap">{r.needs_role ? 'Give a role' : 'Edit'}</Button> },
              ]} />
          )}</Async>
        </Card>
        <Async q={roles}>{(r) => <RolePanel roles={r.items} modules={r.modules} />}</Async>
      </div>
      {edit && roles.data && <PersonModal person={edit === 'new' ? null : edit} roles={roles.data.items} onClose={() => setEdit(null)} />}
    </div>
  )
}

const levelInfo: Record<Level, { label: string; status: 'good' | 'info' | 'neutral'; icon: typeof Eye }> = {
  approve: { label: 'Approves', status: 'good', icon: ShieldCheck }, view: { label: 'Sees', status: 'info', icon: Eye }, none: { label: 'No access', status: 'neutral', icon: Ban },
}

function RolePanel({ roles, modules }: { roles: Role[]; modules: { key: ModuleKey; name: string }[] }) {
  const qc = useQueryClient()
  const [key, setKey] = useState(roles.find((r) => r.key === 'doctor')?.key ?? roles[0]?.key)
  const [editing, setEditing] = useState<Record<string, Level> | null>(null)
  const role = roles.find((r) => r.key === key)
  const save = useMutation({
    mutationFn: () => put(`/platform/roles/${role!.id}/permissions`, { access: editing }),
    onSuccess: () => { setEditing(null); qc.invalidateQueries({ queryKey: ['platform', 'roles'] }) },
  })
  if (!role) return null
  const access = editing ?? role.access
  return (
    <Panel title="Role access" icon={ShieldCheck}
      action={editing ? <div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => setEditing(null)}>Cancel</Button><Button size="sm" loading={save.isPending} onClick={() => save.mutate()}>Save</Button></div>
        : <Button size="sm" variant="ghost" icon={Pencil} onClick={() => setEditing({ ...role.access })}>Edit this role</Button>}>
      <select value={key} onChange={(e) => { setKey(e.target.value); setEditing(null) }}
        className="mb-3 h-10 w-full rounded-xl border border-strong-line bg-white px-3 text-[15px] font-semibold outline-none">
        {roles.map((r) => <option key={r.key} value={r.key}>{r.name} ({r.members})</option>)}
      </select>
      <div className="mb-3 flex items-center gap-2 text-[13px] text-text2"><UsersIcon className="size-4" />{role.members} people hold this role</div>
      <div className="space-y-1.5">
        {modules.map((m) => {
          const lv = access[m.key] ?? 'none'
          const li = levelInfo[lv]
          return (
            <div key={m.key} className="flex items-center gap-3 rounded-xl px-1 py-1.5">
              <ModuleIcon module={m.key} size={32} solid={lv !== 'none'} />
              <span className="flex-1 text-[14px] font-medium">{m.name}</span>
              {editing ? (
                <Segment value={lv} onChange={(v) => setEditing({ ...editing, [m.key]: v })}
                  items={[{ value: 'none', label: 'None' }, { value: 'view', label: 'Sees' }, { value: 'approve', label: 'Approves' }]} />
              ) : <StatusChip status={li.status} icon={li.icon}>{li.label}</StatusChip>}
            </div>
          )
        })}
      </div>
      <Link to="/admin/audit?action=role" className="mt-4 inline-flex items-center gap-1.5 text-[14px] font-semibold text-cobalt-text"><History className="size-4" />See changes in the audit log</Link>
    </Panel>
  )
}

function PersonModal({ person, roles, onClose }: { person: Person | null; roles: Role[]; onClose: () => void }) {
  const qc = useQueryClient()
  const [name, setName] = useState(person?.full_name ?? '')
  const [phone, setPhone] = useState(person?.phone ?? '')
  const [email, setEmail] = useState(person?.email ?? '')
  const [keys, setKeys] = useState<string[]>(person?.roles.map((r) => r.key) ?? [])
  const done = () => { qc.invalidateQueries({ queryKey: ['platform'] }); onClose() }
  const save = useMutation({
    mutationFn: () => person
      ? patch(`/platform/users/${person.id}`, { full_name: name, phone: phone || null, email: email || null, role_keys: keys })
      : post('/platform/users', { full_name: name, phone: phone || null, email: email || null, role_keys: keys }),
    onSuccess: done,
  })
  const setStatus = useMutation({ mutationFn: (s: 'suspend' | 'activate') => post(`/platform/users/${person!.id}/${s}`), onSuccess: done })
  const toggle = (k: string) => setKeys(keys.includes(k) ? keys.filter((x) => x !== k) : [...keys, k])
  return (
    <Modal open onClose={onClose} wide title={person ? <span className="flex items-center gap-2"><Avatar name={person.full_name} size={30} />{person.full_name}</span> : 'Add a person'}
      footer={<>
        {person && (person.status === 'suspended'
          ? <Button variant="success" icon={PlayCircle} className="mr-auto" loading={setStatus.isPending} onClick={() => setStatus.mutate('activate')}>Activate</Button>
          : <Button variant="secondary" icon={PauseCircle} className="mr-auto" loading={setStatus.isPending} onClick={() => setStatus.mutate('suspend')}>Pause account</Button>)}
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button icon={person ? Check : UserPlus} disabled={!name || (!phone && !email)} loading={save.isPending} onClick={() => save.mutate()}>{person ? 'Save' : 'Send invite'}</Button>
      </>}>
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Phone"><Input value={phone} onChange={(e) => setPhone(e.target.value)} /></Field>
        <Field label="Email"><Input value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
      </div>
      <div className="mt-5 mb-2 text-[14px] font-medium">Roles</div>
      <div className="flex flex-wrap gap-2">
        {roles.map((r) => <Chip key={r.key} active={keys.includes(r.key)} icon={keys.includes(r.key) ? Check : undefined} onClick={() => toggle(r.key)}>{r.name}</Chip>)}
      </div>
      {keys.length === 0 && <div className="mt-3"><StatusChip status="watch">Needs a role</StatusChip></div>}
      {(save.error || setStatus.error) && <p className="mt-3 text-critical text-[14px]">{((save.error ?? setStatus.error) as Error).message}</p>}
    </Modal>
  )
}
