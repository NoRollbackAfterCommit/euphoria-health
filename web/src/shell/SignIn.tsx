import { useQuery } from '@tanstack/react-query'
import { Building2, FlaskConical, KeyRound, Lock, RotateCw, Server, ShieldCheck, UserCheck, type LucideIcon } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Button, Field, Input, Select, clsx } from '../components/ui'
import { api, post, tokenStore } from '../lib/api'
import { type Deployment, useDeployment } from '../lib/deployment'

type Cue = { icon: LucideIcon; title: string; text: string }
const signOff: Cue = { icon: UserCheck, title: 'A person signs off', text: 'Every AI draft is reviewed and approved by staff.' }
const noPasswords: Cue = { icon: KeyRound, title: 'No passwords', text: 'One-time codes to your registered phone or email.' }

/** Where-the-data-lives claims follow the server (EH_DEPLOYMENT, AI engines): only a hospital server with real engines says "no cloud". */
function trustCues(d: Deployment): Cue[] {
  if (!d.known) return [signOff, noPasswords]
  const where: Cue = d.cloud
    ? { icon: FlaskConical, title: 'Staging environment', text: d.demoAI ? 'Hosted test server with sample data. AI: demonstration mode.' : 'Hosted test server with sample data.' }
    : d.demoAI
      ? { icon: Server, title: 'Data stays on your hospital server', text: 'AI: demonstration mode until the local models are installed.' }
      : { icon: Server, title: 'Data stays on your hospital server', text: 'AI runs inside the hospital network. No cloud calls.' }
  return [where, signOff, noPasswords]
}

type Lang = 'en' | 'bn' | 'hi'
const T: Record<Lang, { title: string; login: string; send: string; code: string; signIn: string; other: string; resend: string; hospital: string }> = {
  en: { title: 'Sign in', login: 'Phone or email', send: 'Send code', code: 'Six-digit code', signIn: 'Sign in', other: 'Use another phone or email', resend: 'Send a new code', hospital: 'Hospital' },
  bn: { title: 'সাইন ইন', login: 'ফোন বা ইমেল', send: 'কোড পাঠান', code: 'ছয় সংখ্যার কোড', signIn: 'সাইন ইন', other: 'অন্য ফোন বা ইমেল', resend: 'নতুন কোড পাঠান', hospital: 'হাসপাতাল' },
  hi: { title: 'साइन इन', login: 'फ़ोन या ईमेल', send: 'कोड भेजें', code: 'छह अंकों का कोड', signIn: 'साइन इन', other: 'दूसरा फ़ोन या ईमेल', resend: 'नया कोड भेजें', hospital: 'अस्पताल' },
}

/** Six boxes, one digit each; paste fills them all. */
function CodeBoxes({ value, onChange, onDone }: { value: string; onChange: (v: string) => void; onDone: () => void }) {
  const refs = useRef<(HTMLInputElement | null)[]>([])
  useEffect(() => { refs.current[Math.min(value.length, 5)]?.focus() }, [value.length])
  return (
    <div className="flex gap-2" onPaste={(e) => { const d = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6); if (d) { e.preventDefault(); onChange(d) } }}>
      {Array.from({ length: 6 }).map((_, i) => (
        <input key={i} ref={(el) => { refs.current[i] = el }} inputMode="numeric" maxLength={1} aria-label={`Digit ${i + 1}`} autoComplete={i === 0 ? 'one-time-code' : 'off'}
          value={value[i] ?? ''}
          onChange={(e) => { const d = e.target.value.replace(/\D/g, '').slice(-1); if (!d) return; const next = (value.slice(0, i) + d).slice(0, 6); onChange(next) }}
          onKeyDown={(e) => {
            if (e.key === 'Backspace') { e.preventDefault(); onChange(value.slice(0, Math.max(0, value.length - 1))) }
            if (e.key === 'Enter' && value.length === 6) onDone()
          }}
          className={clsx('h-12 w-11 rounded-lg border bg-white text-center text-[20px] font-semibold tabular-nums shadow-[var(--shadow-raise)] outline-none transition-colors',
            i === value.length ? 'border-cobalt ring-[3px] ring-cobalt/15' : value[i] ? 'border-[#98a2b3]' : 'border-strong-line')} />
      ))}
    </div>
  )
}

export function SignIn() {
  const [login, setLogin] = useState('9000000000')
  const [code, setCode] = useState('')
  const [step, setStep] = useState<'login' | 'code'>('login')
  const [err, setErr] = useState<string>()
  const [busy, setBusy] = useState(false)
  const [lang, setLang] = useState<Lang>((localStorage.getItem('eh_lang') as Lang) || 'en')
  const deployment = useDeployment()
  const orgs = useQuery({ queryKey: ['orgs'], queryFn: () => api<{ id: string; name: string; city: string }[]>('/auth/organisations'), retry: false })
  const [org, setOrg] = useState('')
  const t = T[lang]
  useEffect(() => { localStorage.setItem('eh_lang', lang) }, [lang])

  async function send() {
    setBusy(true); setErr(undefined)
    try { await post('/auth/request-code', { login }); setStep('code'); setCode('') } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  async function verify() {
    setBusy(true); setErr(undefined)
    try {
      const { token } = await post<{ token: string }>('/auth/verify', { login, code })
      tokenStore.set(token)
      location.href = '/'
    } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }

  const hospital = orgs.data?.find((o) => o.id === org) ?? orgs.data?.[0]

  return (
    <div className="grid min-h-full bg-white lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      {/* Brand panel */}
      <div className="hidden flex-col bg-midnight px-12 py-10 text-white lg:flex">
        <div className="flex items-center gap-2.5"><img src="/favicon.svg" className="size-8 rounded-[7px] ring-1 ring-white/15" alt="" /><span className="text-[16px] font-semibold tracking-[-0.01em]">Euphoria Health</span></div>
        <div className="my-auto max-w-md py-12">
          <h1 className="text-[30px] leading-[38px] font-semibold tracking-[-0.02em]">Clinical operations, reviewed by your people.</h1>
          <p className="mt-3 text-[15px] leading-6 text-white/70">Lab reports, claims, aftercare, documentation, infection control, physiotherapy and elder care in one hospital system.</p>
          <ul className="mt-10 space-y-5">
            {trustCues(deployment).map(({ icon: I, title, text }) => (
              <li key={title} className="flex gap-3.5">
                <span className="mt-0.5 inline-flex size-8 shrink-0 items-center justify-center rounded-lg border border-white/15 text-[#a9b8ff]"><I className="size-4" strokeWidth={1.9} aria-hidden /></span>
                <div><div className="text-[14px] font-medium">{title}</div><div className="text-[13px] text-white/60">{text}</div></div>
              </li>
            ))}
          </ul>
        </div>
        <div className="flex items-center gap-4 text-[12px] text-white/50">
          {deployment.known && (deployment.hospitalAI ? <>
            <span className="inline-flex items-center gap-1.5"><span className="size-1.5 rounded-full bg-[#12b76a]" aria-hidden />Local AI running</span>
            <span>Nothing leaves the hospital</span>
          </> : <>
            <span className="inline-flex items-center gap-1.5"><span className="size-1.5 rounded-full bg-[#fdb022]" aria-hidden />{deployment.cloud ? 'Staging environment' : 'Hospital server'}</span>
            <span>{deployment.demoAI ? 'AI: demonstration mode' : 'AI engines on this server'}</span>
          </>)}
        </div>
      </div>

      {/* Form */}
      <div className="flex flex-col px-6 py-8 sm:px-12">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 lg:invisible"><img src="/favicon.svg" className="size-7" alt="" /><span className="text-[15px] font-semibold">Euphoria Health</span></div>
          <div className="inline-flex rounded-lg border border-line bg-mist p-0.5" role="group" aria-label="Language">
            {(['en', 'bn', 'hi'] as Lang[]).map((l) => (
              <button key={l} onClick={() => setLang(l)} aria-pressed={lang === l}
                className={clsx('h-7 rounded-md px-2.5 text-[12.5px] font-medium cursor-pointer transition-colors', lang === l ? 'bg-white text-midnight shadow-[0_1px_2px_rgb(16_24_40/0.08)] ring-1 ring-line' : 'text-text2 hover:text-midnight')}>
                {{ en: 'English', bn: 'বাংলা', hi: 'हिंदी' }[l]}
              </button>
            ))}
          </div>
        </div>
        <div className="mx-auto my-auto w-full max-w-[380px] py-10">
          <div className="mb-8">
            <h2 className="text-[24px] leading-8 tracking-[-0.015em]">{t.title}</h2>
            <p className="mt-1 text-[14px] text-text2">{hospital ? `${hospital.name}, ${hospital.city}` : 'Meghna Hospital, Kolkata'}</p>
          </div>
          <div className="space-y-5">
            {step === 'login' ? (
              <>
                <Field label={t.hospital}>
                  <div className="relative"><Building2 className="pointer-events-none absolute left-3 top-2.5 size-4 text-[#98a2b3]" />
                    <Select value={org} onChange={(e) => setOrg(e.target.value)} className="pl-9">
                      {(orgs.data ?? [{ id: '', name: 'Meghna Hospital', city: 'Kolkata' }]).map((o) => <option key={o.id} value={o.id}>{o.name}, {o.city}</option>)}
                    </Select></div>
                </Field>
                <Field label={t.login} help="Demo: 9000000000 (all roles)" error={err}>
                  <Input value={login} onChange={(e) => setLogin(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && send()} autoComplete="username" />
                </Field>
                <Button className="w-full" size="lg" loading={busy} onClick={send}>{t.send}</Button>
              </>
            ) : (
              <>
                <div className="flex items-start gap-2.5 rounded-lg border border-[#abefc6] bg-good-bg px-3.5 py-2.5 text-[13.5px] text-good"><ShieldCheck className="mt-0.5 size-4 shrink-0" aria-hidden /><span><b className="font-semibold">Code sent</b> to {login}</span></div>
                <Field label={t.code} help="Demo code: 123456" error={err}>
                  <CodeBoxes value={code} onChange={setCode} onDone={verify} />
                </Field>
                <Button className="w-full" size="lg" loading={busy} disabled={code.length !== 6} onClick={verify}>{t.signIn}</Button>
                <div className="flex justify-between text-[13px] font-medium text-cobalt-text">
                  <button className="cursor-pointer hover:underline" onClick={() => setStep('login')}>{t.other}</button>
                  <button className="inline-flex cursor-pointer items-center gap-1 hover:underline" onClick={send}><RotateCw className="size-3.5" />{t.resend}</button>
                </div>
              </>
            )}
          </div>
          <p className="mt-10 flex items-center gap-1.5 border-t border-line pt-5 text-[12px] text-text3"><Lock className="size-3.5" aria-hidden />Authorised hospital staff only. Access is logged.</p>
        </div>
      </div>
    </div>
  )
}
