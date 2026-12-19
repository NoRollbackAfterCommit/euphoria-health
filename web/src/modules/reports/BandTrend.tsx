/** Trend line with the report's own range as a green band; the band always stays in view (extends the axis). */
import { Area, AreaChart, CartesianGrid, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export function BandTrend({ data, color = '#8B5CF6', band, unit, height = 240, name = 'Value' }: {
  data: { when: string; value: number }[]; color?: string; band?: [number, number]; unit?: string; height?: number; name?: string
}) {
  const id = `bt${color.slice(1)}`
  const axis = { stroke: '#5B6585', fontSize: 12.5, tickLine: false, axisLine: false }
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
