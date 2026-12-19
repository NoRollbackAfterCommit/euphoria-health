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
export const inr = (n?: number | null) =>
  n == null ? '—' : '₹' + Number(n).toLocaleString('en-IN', { maximumFractionDigits: 0 })
export const initials = (name: string) =>
  name.replace(/^(Dr|Sr)\.\s*/, '').split(/\s+/).map((p) => p[0]).slice(0, 2).join('').toUpperCase()
