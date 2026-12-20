import { ArrowLeft, Lock } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Button, Card } from '../components/ui'
import { moduleTheme } from '../modules/theme'
import type { ModuleDef } from '../modules/types'

/** Shown when someone opens a module their roles do not allow (the server refuses the data as well). */
export function NoAccess({ mod }: { mod: ModuleDef }) {
  const t = moduleTheme[mod.key]
  const what = mod.key === 'platform' ? 'Administration' : mod.name
  return (
    <Card className="mx-auto mt-10 flex max-w-lg flex-col items-center gap-3 px-8 py-10 text-center">
      <span className="relative inline-flex size-12 items-center justify-center rounded-[10px] border border-line bg-subtle" style={{ color: t.hex }}>
        <mod.icon className="size-6" strokeWidth={1.8} />
        <span className="absolute -bottom-1.5 -right-1.5 inline-flex size-6 items-center justify-center rounded-full bg-midnight text-white ring-2 ring-white">
          <Lock className="size-3" />
        </span>
      </span>
      <h1 className="text-[18px]">No access</h1>
      <p className="max-w-sm text-[14px] text-text2">Your role does not include <b className="text-midnight">{what}</b>. Ask your administrator if you need it for your work.</p>
      <Link to="/"><Button icon={ArrowLeft} variant="secondary">Back to suite home</Button></Link>
    </Card>
  )
}
