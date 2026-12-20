import type { ModuleKey } from './types'

/**
 * Module accents. They identify a module in small doses only: a nav dot, an icon tint, a thin indicator, a chart series.
 * Never use them as full backgrounds. Tailwind classes are spelled out so the compiler keeps them.
 */
export const moduleTheme: Record<ModuleKey, {
  hex: string; tint: string; textHex: string
  bg: string; bgTint: string; text: string; ring: string; border: string
}> = {
  platform: { hex: '#3B5BDB', tint: '#EEF1FC', textHex: '#2F47AD', bg: 'bg-platform-500', bgTint: 'bg-platform-100', text: 'text-platform-700', ring: 'ring-platform-500', border: 'border-platform-500' },
  reports: { hex: '#7A5AC8', tint: '#F3F0FA', textHex: '#5E43A3', bg: 'bg-reports-500', bgTint: 'bg-reports-100', text: 'text-reports-700', ring: 'ring-reports-500', border: 'border-reports-500' },
  claims: { hex: '#C27A1A', tint: '#FBF4EA', textHex: '#8A5410', bg: 'bg-claims-500', bgTint: 'bg-claims-100', text: 'text-claims-700', ring: 'ring-claims-500', border: 'border-claims-500' },
  aftercare: { hex: '#B5527A', tint: '#FAF0F4', textHex: '#8E3A5C', bg: 'bg-aftercare-500', bgTint: 'bg-aftercare-100', text: 'text-aftercare-700', ring: 'ring-aftercare-500', border: 'border-aftercare-500' },
  scribe: { hex: '#108A80', tint: '#EBF6F5', textHex: '#0B6A62', bg: 'bg-scribe-500', bgTint: 'bg-scribe-100', text: 'text-scribe-700', ring: 'ring-scribe-500', border: 'border-scribe-500' },
  infection: { hex: '#B9474F', tint: '#FBEFEF', textHex: '#923339', bg: 'bg-infection-500', bgTint: 'bg-infection-100', text: 'text-infection-700', ring: 'ring-infection-500', border: 'border-infection-500' },
  physio: { hex: '#3F8F5A', tint: '#EEF6F0', textHex: '#2C6B42', bg: 'bg-physio-500', bgTint: 'bg-physio-100', text: 'text-physio-700', ring: 'ring-physio-500', border: 'border-physio-500' },
  eldercare: { hex: '#3A7CC0', tint: '#EEF4FA', textHex: '#285E96', bg: 'bg-eldercare-500', bgTint: 'bg-eldercare-100', text: 'text-eldercare-700', ring: 'ring-eldercare-500', border: 'border-eldercare-500' },
}

/**
 * Categorical chart palette, assigned in this fixed order (never cycled past 8; fold extras into "Other").
 * Validated for colour-vision deficiency on white (adjacent ΔE ≥ 12, normal-vision ΔE ≥ 16).
 * Slots 2 and 4 are under 3:1 on white, so charts that use them keep a legend, tooltip or direct labels.
 */
export const chartPalette = ['#3B5BDB', '#D9822B', '#109B8E', '#C9A227', '#B5527A', '#7A5AC8', '#3F8F5A', '#4C8BD6']

/**
 * Quiet badge colours for each chartPalette slot: [tint background, same-hue text, hairline border].
 * Text on tint is ≥ 5.5:1 (WCAG AA). Use for categorical labels (groups, numbered parts), never for status.
 */
export const chartTints: [bg: string, fg: string, border: string][] = [
  ['#EBEFFB', '#3654C9', '#C8D1F5'], ['#FBF2EA', '#8D541C', '#F4DCC4'], ['#E7F5F4', '#0B6C63', '#BCE3DF'], ['#FAF6E9', '#776017', '#F0E5C3'],
  ['#F8EEF2', '#964465', '#EACFDA'], ['#F2EEFA', '#6A4EAE', '#DAD1F0'], ['#ECF4EE', '#306D44', '#C9E0D1'], ['#EDF3FB', '#366398', '#CDDFF4'],
]
/** Inline style for a categorical badge in palette slot `i`. */
export const chartTintStyle = (i: number) => {
  const [background, color, border] = chartTints[((i % chartTints.length) + chartTints.length) % chartTints.length]
  return { background, color, boxShadow: `inset 0 0 0 1px ${border}` }
}

/** Neutral ink for chart axes, gridlines and tooltips. */
export const chartInk = { axis: '#667085', grid: '#EEF0F3', tooltipBorder: '#E4E7EC' }
