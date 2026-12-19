export const fmtDate = (s?: string | null) =>
  s ? new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—'
export const fmtTime = (s?: string | null) =>
  s ? new Date(s).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }) : '—'
export const fmtDateTime = (s?: string | null) => (s ? `${fmtDate(s)}, ${fmtTime(s)}` : '—')
export function ago(s?: string | null) {
  if (!s) return '—'
  const m = Math.round((Date.now() - new Date(s).getTime()) / 60000)
  if (m < 1) return 'just now'
  if (m < 60) return `${m} min ago`
  const h = Math.round(m / 60)
  if (h < 24) return `${h} h ago`
  return `${Math.round(h / 24)} d ago`
}
export const initials = (name: string) =>
  name.replace(/^(Dr|Sr)\.\s*/, '').split(/\s+/).map((p) => p[0]).slice(0, 2).join('').toUpperCase()
/** "5 Mar" — short day label for charts and lists. */
export const fmtDay = (s: string | Date) => new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
/** Seconds as m:ss, e.g. 75 → "1:15". */
export const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
/** Patient languages in their own script (order is the order offered in pickers). */
export const LANG_LABEL: Record<string, string> = { bn: 'বাংলা', hi: 'हिंदी', en: 'English' }
