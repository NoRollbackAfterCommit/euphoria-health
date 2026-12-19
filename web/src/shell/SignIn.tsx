import { Cpu, FlaskConical, HeartHandshake, Mic, PersonStanding, ReceiptIndianRupee, ShieldCheck, Bug, House, Smartphone } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button, Field, Input } from '../components/ui'
import { post, tokenStore } from '../lib/api'

const floating = [
  { icon: FlaskConical, c: '#8B5CF6' }, { icon: ReceiptIndianRupee, c: '#F59E0B' }, { icon: HeartHandshake, c: '#EC4899' },
  { icon: Mic, c: '#14B8A6' }, { icon: Bug, c: '#F43F5E' }, { icon: PersonStanding, c: '#22C55E' }, { icon: House, c: '#0EA5E9' },
]

export function SignIn() {
  const nav = useNavigate()
  const [login, setLogin] = useState('9000000000')
  const [code, setCode] = useState('')
  const [step, setStep] = useState<'login' | 'code'>('login')
  const [err, setErr] = useState<string>()
  const [busy, setBusy] = useState(false)

  async function send() {
    setBusy(true); setErr(undefined)
    try { await post('/auth/request-code', { login }); setStep('code') } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  async function verify() {
    setBusy(true); setErr(undefined)
    try {
      const { token } = await post<{ token: string }>('/auth/verify', { login, code })
      tokenStore.set(token)
      location.href = '/'
    } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  void nav

  return (
    <div className="grid min-h-full lg:grid-cols-2">
      <div className="relative hidden overflow-hidden bg-midnight p-12 text-white lg:flex lg:flex-col">
        <div className="absolute -left-24 -top-24 size-96 rounded-full bg-cobalt/50 blur-3xl" />
        <div className="absolute -bottom-32 right-0 size-96 rounded-full bg-[#EC4899]/30 blur-3xl" />
        <div className="relative flex items-center gap-3"><img src="/favicon.svg" className="size-11" alt="" /><span className="font-heading text-[22px]">Euphoria Health</span></div>
        <div className="relative mt-auto">
          <div className="mb-8 grid w-fit grid-cols-4 gap-3">
            {floating.map(({ icon: I, c }, i) => (
              <span key={i} className="inline-flex size-16 items-center justify-center rounded-2xl animate-rise" style={{ background: `linear-gradient(135deg, ${c}, ${c}99)`, animationDelay: `${i * 70}ms` }}>
                <I className="size-8" strokeWidth={1.8} />
              </span>
            ))}
          </div>
          <h1 className="text-[40px] leading-[46px]">Seven AI helpers.<br />One hospital.</h1>
          <div className="mt-6 flex items-center gap-3 rounded-2xl bg-white/10 p-4 w-fit">
            <Cpu className="size-6 text-aqua" /><div className="text-[14px]"><b>Local AI is running</b><div className="text-white/70">Nothing leaves the hospital</div></div>
          </div>
        </div>
      </div>
      <div className="flex items-center justify-center p-8">
        <div className="w-full max-w-sm space-y-6">
          <div>
            <h2 className="text-[30px] leading-9">Sign in</h2>
            <p className="text-text2">Meghna Hospital, Kolkata</p>
          </div>
          {step === 'login' ? (
            <>
              <Field label="Phone or email" help="Demo: 9000000000 (all roles)"><Input value={login} onChange={(e) => setLogin(e.target.value)} /></Field>
              <Button className="w-full" size="lg" icon={Smartphone} loading={busy} onClick={send}>Send code</Button>
            </>
          ) : (
            <>
              <Field label="Six-digit code" help="Demo code: 123456" error={err}>
                <Input autoFocus inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
                  onKeyDown={(e) => e.key === 'Enter' && verify()} className="tracking-[.5em] text-center text-[20px] h-12" />
              </Field>
              <Button className="w-full" size="lg" icon={ShieldCheck} loading={busy} onClick={verify}>Sign in</Button>
              <button className="w-full text-[14px] font-semibold text-cobalt-text cursor-pointer" onClick={() => setStep('login')}>Use another phone or email</button>
            </>
          )}
          {step === 'login' && err && <p className="text-critical text-[14px]">{err}</p>}
        </div>
      </div>
    </div>
  )
}
