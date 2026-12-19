import { useQuery } from '@tanstack/react-query'
import { Building2, Bug, CloudOff, Cpu, FlaskConical, HeartHandshake, House, Mic, PersonStanding, ReceiptIndianRupee, RotateCw, ShieldCheck, Smartphone } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Button, Field, Input, Select, clsx } from '../components/ui'
import { api, post, tokenStore } from '../lib/api'

const floating = [
  { icon: FlaskConical, c: '#8B5CF6' }, { icon: ReceiptIndianRupee, c: '#F59E0B' }, { icon: HeartHandshake, c: '#EC4899' },
  { icon: Mic, c: '#14B8A6' }, { icon: Bug, c: '#F43F5E' }, { icon: PersonStanding, c: '#22C55E' }, { icon: House, c: '#0EA5E9' },
]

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
          className={clsx('h-14 w-12 rounded-xl border-2 bg-white text-center font-heading text-[24px] outline-none transition',
            value[i] ? 'border-cobalt bg-cobalt-tint/40' : i === value.length ? 'border-cobalt ring-4 ring-cobalt/15' : 'border-strong-line')} />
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
          <div className="mt-6 flex w-fit flex-wrap gap-3">
            <div className="flex items-center gap-3 rounded-2xl bg-white/10 p-4">
              <span className="relative inline-flex"><Cpu className="size-6 text-aqua" /><span className="absolute -right-1 -top-1 size-2.5 rounded-full bg-[#22C55E] animate-pulse" /></span>
              <div className="text-[14px]"><b>Local AI is running</b><div className="text-white/70">Nothing leaves the hospital</div></div>
            </div>
            <div className="flex items-center gap-3 rounded-2xl bg-white/10 p-4"><CloudOff className="size-6 text-aqua" /><div className="text-[14px]"><b>0 cloud calls</b><div className="text-white/70">No passwords either</div></div></div>
          </div>
        </div>
      </div>
      <div className="flex items-center justify-center p-8">
        <div className="w-full max-w-sm space-y-6">
          <div className="flex justify-end gap-1 rounded-xl">
            {(['en', 'bn', 'hi'] as Lang[]).map((l) => (
              <button key={l} onClick={() => setLang(l)} className={clsx('h-8 rounded-lg px-3 text-[13px] font-semibold cursor-pointer', lang === l ? 'bg-midnight text-white' : 'text-text2 hover:bg-white')}>
                {{ en: 'English', bn: 'বাংলা', hi: 'हिंदी' }[l]}
              </button>
            ))}
          </div>
          <div>
            <h2 className="text-[30px] leading-9">{t.title}</h2>
            <p className="text-text2">{orgs.data?.find((o) => o.id === org)?.name ?? orgs.data?.[0]?.name ?? 'Meghna Hospital'}, Kolkata</p>
          </div>
          {step === 'login' ? (
            <>
              <Field label={t.hospital}>
                <div className="relative"><Building2 className="pointer-events-none absolute left-3 top-3 size-4 text-text3" />
                  <Select value={org} onChange={(e) => setOrg(e.target.value)} className="pl-9">
                    {(orgs.data ?? [{ id: '', name: 'Meghna Hospital', city: 'Kolkata' }]).map((o) => <option key={o.id} value={o.id}>{o.name}, {o.city}</option>)}
                  </Select></div>
              </Field>
              <Field label={t.login} help="Demo: 9000000000 (all roles)" error={err}>
                <Input value={login} onChange={(e) => setLogin(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && send()} />
              </Field>
              <Button className="w-full" size="lg" icon={Smartphone} loading={busy} onClick={send}>{t.send}</Button>
            </>
          ) : (
            <>
              <div className="rounded-2xl bg-good-bg px-4 py-3 text-[14px] text-good"><b>Code sent</b> to {login}</div>
              <Field label={t.code} help="Demo code: 123456" error={err}>
                <CodeBoxes value={code} onChange={setCode} onDone={verify} />
              </Field>
              <Button className="w-full" size="lg" icon={ShieldCheck} loading={busy} disabled={code.length !== 6} onClick={verify}>{t.signIn}</Button>
              <div className="flex justify-between text-[14px] font-semibold text-cobalt-text">
                <button className="cursor-pointer" onClick={() => setStep('login')}>{t.other}</button>
                <button className="inline-flex cursor-pointer items-center gap-1" onClick={send}><RotateCw className="size-3.5" />{t.resend}</button>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
