import { execFileSync } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { API_URL, DATABASE_URL, PERSONAS, PYTHON, WEB_URL, authFile, type Persona } from './env'

/** Reset + seed the e2e database, then sign in each persona and save its token as storage state. */
export default async function globalSetup() {
  const backend = resolve(__dirname, '../backend')
  if (!process.env.E2E_SKIP_SEED) {
    execFileSync(PYTHON, ['-m', 'seeds.run'], { cwd: backend, env: { ...process.env, EH_DATABASE_URL: DATABASE_URL }, stdio: 'inherit' })
  }
  mkdirSync(resolve(__dirname, '.auth'), { recursive: true })
  for (const [name, phone] of Object.entries(PERSONAS) as [Persona, string][]) {
    await fetch(`${API_URL}/api/auth/request-code`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ login: phone }) })
    const res = await fetch(`${API_URL}/api/auth/verify`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ login: phone, code: '123456' }) })
    if (!res.ok) throw new Error(`Sign-in for ${name} failed: ${res.status} ${await res.text()}`)
    const { token } = (await res.json()) as { token: string }
    const state = { cookies: [], origins: [{ origin: WEB_URL, localStorage: [{ name: 'eh_token', value: token }, { name: 'eh_lang', value: 'en' }] }] }
    writeFileSync(resolve(__dirname, authFile(name)), JSON.stringify(state, null, 2))
  }
}
