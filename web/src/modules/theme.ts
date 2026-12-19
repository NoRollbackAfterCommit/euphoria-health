import type { ModuleKey } from './types'

/** Signature colours per module. Tailwind classes are spelled out so the compiler keeps them. */
export const moduleTheme: Record<ModuleKey, {
  hex: string; hex2: string; tint: string
  bg: string; bgTint: string; text: string; ring: string; gradient: string; border: string
}> = {
  platform: { hex: '#2545F5', hex2: '#19C2D8', tint: '#E9EDFF', bg: 'bg-platform-500', bgTint: 'bg-platform-100', text: 'text-platform-700', ring: 'ring-platform-500', border: 'border-platform-500', gradient: 'from-[#2545F5] via-[#4f46e5] to-[#19C2D8]' },
  reports: { hex: '#8B5CF6', hex2: '#EC4899', tint: '#F1EAFF', bg: 'bg-reports-500', bgTint: 'bg-reports-100', text: 'text-reports-700', ring: 'ring-reports-500', border: 'border-reports-500', gradient: 'from-[#7c3aed] via-[#8b5cf6] to-[#ec4899]' },
  claims: { hex: '#F59E0B', hex2: '#F97316', tint: '#FFF4DC', bg: 'bg-claims-500', bgTint: 'bg-claims-100', text: 'text-claims-700', ring: 'ring-claims-500', border: 'border-claims-500', gradient: 'from-[#f97316] via-[#f59e0b] to-[#facc15]' },
  aftercare: { hex: '#EC4899', hex2: '#8B5CF6', tint: '#FDE7F3', bg: 'bg-aftercare-500', bgTint: 'bg-aftercare-100', text: 'text-aftercare-700', ring: 'ring-aftercare-500', border: 'border-aftercare-500', gradient: 'from-[#db2777] via-[#ec4899] to-[#f472b6]' },
  scribe: { hex: '#14B8A6', hex2: '#0EA5E9', tint: '#DCFAF5', bg: 'bg-scribe-500', bgTint: 'bg-scribe-100', text: 'text-scribe-700', ring: 'ring-scribe-500', border: 'border-scribe-500', gradient: 'from-[#0d9488] via-[#14b8a6] to-[#22d3ee]' },
  infection: { hex: '#F43F5E', hex2: '#F97316', tint: '#FFE6EA', bg: 'bg-infection-500', bgTint: 'bg-infection-100', text: 'text-infection-700', ring: 'ring-infection-500', border: 'border-infection-500', gradient: 'from-[#e11d48] via-[#f43f5e] to-[#fb923c]' },
  physio: { hex: '#22C55E', hex2: '#14B8A6', tint: '#E3F9EA', bg: 'bg-physio-500', bgTint: 'bg-physio-100', text: 'text-physio-700', ring: 'ring-physio-500', border: 'border-physio-500', gradient: 'from-[#16a34a] via-[#22c55e] to-[#a3e635]' },
  eldercare: { hex: '#0EA5E9', hex2: '#6366F1', tint: '#E0F4FE', bg: 'bg-eldercare-500', bgTint: 'bg-eldercare-100', text: 'text-eldercare-700', ring: 'ring-eldercare-500', border: 'border-eldercare-500', gradient: 'from-[#0284c7] via-[#0ea5e9] to-[#6366f1]' },
}

/** A bright categorical palette for charts with several series. */
export const chartPalette = ['#2545F5', '#EC4899', '#F59E0B', '#14B8A6', '#8B5CF6', '#22C55E', '#F43F5E', '#0EA5E9']
