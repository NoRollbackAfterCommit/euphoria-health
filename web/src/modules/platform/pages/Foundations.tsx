import { Check, Palette, ShieldCheck, Type } from 'lucide-react'
import { useState } from 'react'
import {
  ApprovalBar, Avatar, Button, Card, Chip, DarkPanel, DataTable, Field, Input, LocalAIBadge, PageTitle, Panel, ProgressBar, ProgressRing,
  SampleDataChip, SourceChip, Sparkline, StatusChip, Steps, Toggle,
} from '../../../components/ui'
import { moduleTheme } from '../../theme'
import type { ModuleKey } from '../../types'
import { ModuleIcon, moduleName } from '../lib'

const BASE = [
  { name: 'Midnight', hex: '#0E1633' }, { name: 'Cobalt', hex: '#2545F5' }, { name: 'Aqua', hex: '#19C2D8' }, { name: 'Mist', hex: '#F3F5FA', dark: true },
  { name: 'Critical', hex: '#C62839' }, { name: 'Watch', hex: '#8F5400' }, { name: 'Good', hex: '#0C7A4D' }, { name: 'Info', hex: '#1B34C4' },
]

export function Foundations() {
  const [approved, setApproved] = useState(false)
  const [on, setOn] = useState(true)
  const [chip, setChip] = useState(true)
  return (
    <div className="space-y-5">
      <PageTitle title="Foundations" subtitle="The design system on one board" actions={<SampleDataChip />} />

      <Panel title="Module colours" icon={Palette}>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-8">
          {(Object.keys(moduleTheme) as ModuleKey[]).map((k) => (
            <div key={k} className="overflow-hidden rounded-2xl border border-line">
              <div className={`flex h-20 items-center justify-center bg-gradient-to-br ${moduleTheme[k].gradient}`}><ModuleIcon module={k} size={40} solid={false} /></div>
              <div className="p-2 text-[12.5px]"><div className="font-semibold">{moduleName[k]}</div><div className="font-mono text-text3">{moduleTheme[k].hex}</div></div>
            </div>
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          {BASE.map((b) => (
            <span key={b.name} className="inline-flex items-center gap-2 rounded-full border border-line py-1 pl-1 pr-3 text-[12.5px]">
              <span className="size-6 rounded-full border border-line" style={{ background: b.hex }} /><b>{b.name}</b><span className="font-mono text-text3">{b.hex}</span>
            </span>
          ))}
        </div>
      </Panel>

      <div className="grid gap-5 xl:grid-cols-2">
        <Panel title="Type in three scripts" icon={Type} color="reports">
          <div className="space-y-3">
            <div><div className="text-[12px] text-text3">Anek Latin · heading 28</div><h2 className="text-[28px] leading-9">Report ready to release</h2></div>
            <div><div className="text-[12px] text-text3">Hind Siliguri · বাংলা</div><p className="text-[20px] leading-8">আপনার রিপোর্ট তৈরি। ডাক্তার সই করেছেন।</p></div>
            <div><div className="text-[12px] text-text3">Hind · हिंदी</div><p className="text-[20px] leading-8">आपकी रिपोर्ट तैयार है। डॉक्टर ने हस्ताक्षर किए हैं।</p></div>
            <div><div className="text-[12px] text-text3">Body 15</div><p>Short labels, one to three words. Long help lives in tooltips.</p></div>
          </div>
        </Panel>
        <Panel title="Buttons and chips" icon={Check} color="claims">
          <div className="flex flex-wrap gap-2"><Button>Primary</Button><Button variant="secondary">Secondary</Button><Button variant="ghost">Ghost</Button><Button variant="success">Approve</Button><Button variant="danger">Delete</Button><Button loading>Saving</Button></div>
          <div className="mt-4 flex flex-wrap gap-2">
            <StatusChip status="critical">Critical</StatusChip><StatusChip status="watch">Watch</StatusChip><StatusChip status="good">Good</StatusChip><StatusChip status="info">Info</StatusChip><StatusChip status="neutral">Neutral</StatusChip>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <Chip active={chip} onClick={() => setChip(!chip)}>Filter chip</Chip><Chip color="aftercare" active>Aftercare</Chip><SourceChip>Discharge summary, p. 3</SourceChip><LocalAIBadge /><SampleDataChip />
          </div>
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Panel title="Field" color="aftercare">
          <div className="space-y-4">
            <Field label="Phone" help="Ten digits"><Input defaultValue="9000000000" /></Field>
            <Field label="Six-digit code" error="That code is not right. Check it or send a new one."><Input defaultValue="12345" className="!border-critical" /></Field>
          </div>
        </Panel>
        <Panel title="Visuals" color="scribe">
          <div className="flex items-center gap-4"><ProgressRing value={72} color="#14B8A6" /><ProgressRing value={3} max={5} color="#EC4899" label="3/5" /><Sparkline data={[3, 5, 4, 7, 6, 9, 8]} color="#8B5CF6" /></div>
          <ProgressBar className="mt-4" value={64} color="#F59E0B" />
          <div className="mt-4"><Steps steps={['Read', 'Check', 'Approve', 'Sent']} current={2} color="scribe" /></div>
        </Panel>
        <Panel title="Table row" color="physio">
          <DataTable rowKey={(r) => r.n} rows={[{ n: 'Mitali Das', s: 'good' }, { n: 'Abdul Karim', s: 'watch' }] as { n: string; s: 'good' | 'watch' }[]} columns={[
            { key: 'n', header: 'Patient', render: (r) => <span className="flex items-center gap-2"><Avatar name={r.n} size={28} />{r.n}</span> },
            { key: 's', header: 'State', render: (r) => <StatusChip status={r.s}>{r.s === 'good' ? 'Ready' : 'Check'}</StatusChip> },
          ]} />
        </Panel>
      </div>

      <Card className="space-y-3 p-5">
        <div className="flex items-center gap-2"><ShieldCheck className="size-5 text-cobalt" /><h2 className="flex-1 text-[18px]">Approval bar: before and after</h2><Button size="sm" variant="ghost" onClick={() => setApproved(false)}>Reset</Button></div>
        {approved ? <ApprovalBar who="" role="" primary="" onPrimary={() => {}} done={{ by: 'Nandini Ghosh', at: 'just now' }} />
          : <ApprovalBar who="Nandini Ghosh" role="Operations lead" primary="Approve and send" onPrimary={() => setApproved(true)} onSendBack={() => {}} />}
      </Card>

      <DarkPanel>
        <div className="mb-4 text-[18px] font-heading">Controls on a Midnight surface</div>
        <div className="flex flex-wrap items-center gap-3">
          <Button>Primary</Button><Button variant="secondary">Secondary</Button>
          <span className="rounded-full bg-white/10 px-3 py-1 text-[13px]">Local AI is running</span>
          <span className="[&_span]:text-white"><Toggle checked={on} onChange={setOn} label="App lock" /></span>
          <div className="flex gap-1.5">{(Object.keys(moduleTheme) as ModuleKey[]).map((k) => <ModuleIcon key={k} module={k} size={34} />)}</div>
        </div>
      </DarkPanel>
    </div>
  )
}
