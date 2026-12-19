/** Colourful chart wrappers over recharts. Axes carry units; status is never colour-only. */
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ReferenceArea,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { chartPalette } from '../modules/theme'

const axis = { stroke: '#5B6585', fontSize: 12.5, tickLine: false, axisLine: false }
const tooltipStyle = { borderRadius: 12, border: '1px solid #E1E6F0', boxShadow: '0 8px 24px -12px rgba(14,22,51,.3)', fontSize: 13 }

type Series = { key: string; label: string; color?: string }

export function TrendChart({ data, x, series, height = 240, unit, band }: {
  data: Record<string, unknown>[]; x: string; series: Series[]; height?: number; unit?: string; band?: [number, number]
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: -8, bottom: 0 }}>
        <defs>
          {series.map((s, i) => {
            const c = s.color ?? chartPalette[i % chartPalette.length]
            return (
              <linearGradient key={s.key} id={`g-${s.key}`} x1="0" x2="0" y1="0" y2="1">
                <stop offset="0" stopColor={c} stopOpacity={0.35} /><stop offset="1" stopColor={c} stopOpacity={0} />
              </linearGradient>
            )
          })}
        </defs>
        <CartesianGrid stroke="#E1E6F0" vertical={false} />
        {band && <ReferenceArea y1={band[0]} y2={band[1]} fill="#E2F5EA" fillOpacity={0.8} />}
        <XAxis dataKey={x} {...axis} />
        <YAxis {...axis} unit={unit} width={56} />
        <Tooltip contentStyle={tooltipStyle} />
        {series.length > 1 && <Legend iconType="circle" wrapperStyle={{ fontSize: 13 }} />}
        {series.map((s, i) => {
          const c = s.color ?? chartPalette[i % chartPalette.length]
          return <Area key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={c} strokeWidth={2.5} fill={`url(#g-${s.key})`} dot={{ r: 3, fill: c }} />
        })}
      </AreaChart>
    </ResponsiveContainer>
  )
}

export function LineTrend({ data, x, series, height = 240, unit }: { data: Record<string, unknown>[]; x: string; series: Series[]; height?: number; unit?: string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 8, left: -8, bottom: 0 }}>
        <CartesianGrid stroke="#E1E6F0" vertical={false} />
        <XAxis dataKey={x} {...axis} /><YAxis {...axis} unit={unit} width={56} />
        <Tooltip contentStyle={tooltipStyle} />
        {series.length > 1 && <Legend iconType="circle" wrapperStyle={{ fontSize: 13 }} />}
        {series.map((s, i) => <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={s.color ?? chartPalette[i % chartPalette.length]} strokeWidth={2.5} dot={{ r: 3 }} />)}
      </LineChart>
    </ResponsiveContainer>
  )
}

export function BarsChart({ data, x, series, height = 240, unit, stacked, colorByIndex, layout = 'horizontal' }: {
  data: Record<string, unknown>[]; x: string; series: Series[]; height?: number; unit?: string; stacked?: boolean; colorByIndex?: boolean; layout?: 'horizontal' | 'vertical'
}) {
  const vertical = layout === 'vertical'
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout={layout} margin={{ top: 8, right: 8, left: vertical ? 8 : -8, bottom: 0 }}>
        <CartesianGrid stroke="#E1E6F0" vertical={vertical} horizontal={!vertical} />
        {vertical ? <><XAxis type="number" {...axis} unit={unit} /><YAxis type="category" dataKey={x} {...axis} width={120} /></>
          : <><XAxis dataKey={x} {...axis} /><YAxis {...axis} unit={unit} width={56} /></>}
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: '#F3F5FA' }} />
        {series.length > 1 && <Legend iconType="circle" wrapperStyle={{ fontSize: 13 }} />}
        {series.map((s, i) => (
          <Bar key={s.key} dataKey={s.key} name={s.label} stackId={stacked ? 'a' : undefined} fill={s.color ?? chartPalette[i % chartPalette.length]} radius={stacked ? 0 : vertical ? [0, 8, 8, 0] : [8, 8, 0, 0]} maxBarSize={36}>
            {colorByIndex && data.map((_, j) => <Cell key={j} fill={chartPalette[j % chartPalette.length]} />)}
          </Bar>
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}

/** Donut with the total in the middle and a written legend (colour is never the only signal). */
export function Donut({ data, height = 200, center }: { data: { name: string; value: number; color?: string }[]; height?: number; center?: React.ReactNode }) {
  return (
    <div className="flex items-center gap-4">
      <div className="relative" style={{ width: height, height }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" innerRadius="62%" outerRadius="100%" paddingAngle={2} stroke="none">
              {data.map((d, i) => <Cell key={d.name} fill={d.color ?? chartPalette[i % chartPalette.length]} />)}
            </Pie>
            <Tooltip contentStyle={tooltipStyle} />
          </PieChart>
        </ResponsiveContainer>
        {center && <div className="absolute inset-0 flex items-center justify-center text-center font-heading text-[22px]">{center}</div>}
      </div>
      <ul className="space-y-1.5 text-[13px]">
        {data.map((d, i) => (
          <li key={d.name} className="flex items-center gap-2">
            <span className="size-2.5 rounded-full" style={{ background: d.color ?? chartPalette[i % chartPalette.length] }} />
            <span className="text-text2">{d.name}</span><b className="ml-auto pl-3">{d.value}</b>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** Coloured heat cell grid, e.g. antibiogram or ward map. value 0..100 */
export function HeatCell({ value, label }: { value: number | null; label?: string }) {
  if (value == null) return <span className="inline-flex h-9 w-full items-center justify-center rounded-lg bg-mist text-text3 text-[12px]">—</span>
  const bg = value >= 80 ? '#22C55E' : value >= 60 ? '#A3E635' : value >= 40 ? '#F59E0B' : '#F43F5E'
  return <span className="inline-flex h-9 w-full items-center justify-center rounded-lg text-[13px] font-semibold text-white" style={{ background: bg }}>{label ?? `${value}%`}</span>
}

/** Trend line with the report's own range as a green band; the band always stays in view (extends the axis). */
export function BandTrend({ data, color = '#8B5CF6', band, unit, height = 240, name = 'Value' }: {
  data: { when: string; value: number }[]; color?: string; band?: [number, number]; unit?: string; height?: number; name?: string
}) {
  const id = `bt${color.slice(1)}`
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 10, right: 12, left: -6, bottom: 0 }}>
        <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={color} stopOpacity={0.35} /><stop offset="1" stopColor={color} stopOpacity={0} /></linearGradient></defs>
        <CartesianGrid stroke="#E1E6F0" vertical={false} />
        {band && <ReferenceArea y1={band[0]} y2={band[1]} fill="#BBF7D0" fillOpacity={0.55} ifOverflow="extendDomain" />}
        <XAxis dataKey="when" {...axis} />
        <YAxis {...axis} unit={unit} width={56} domain={['auto', 'auto']} />
        <Tooltip contentStyle={{ borderRadius: 12, border: '1px solid #E1E6F0', fontSize: 13 }} />
        <Area type="monotone" dataKey="value" name={name} stroke={color} strokeWidth={2.5} fill={`url(#${id})`}
          dot={{ r: 4, fill: color, stroke: '#fff', strokeWidth: 2 }} activeDot={{ r: 6 }} />
      </AreaChart>
    </ResponsiveContainer>
  )
}
