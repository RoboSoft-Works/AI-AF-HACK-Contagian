import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Condition } from '../../api/types'

export type Series = Condition & { color: string }

const percent = (v: number) => `${Math.round(v * 100)}%`

/** Mean prevalence per round for each condition, with a 95% CI band. */
export function AdoptionCurves({ series }: { series: Series[] }) {
  const length = Math.max(0, ...series.map((s) => s.curve.length))
  const data = Array.from({ length }, (_, i) => {
    const row: Record<string, number | [number, number]> = { round: i + 1 }
    series.forEach((s, j) => {
      const point = s.curve[i]
      if (!point) return
      row[`mean${j}`] = point.mean!
      row[`ci${j}`] = [point.lo!, point.hi!]
    })
    return row
  })

  return (
    <ResponsiveContainer width="100%" height={320}>
      <ComposedChart data={data} margin={{ left: -10, right: 8 }}>
        <CartesianGrid stroke="#2b323c" />
        <XAxis dataKey="round" stroke="#8b949e" />
        <YAxis domain={[0, 1]} tickFormatter={percent} stroke="#8b949e" />
        <Tooltip
          contentStyle={{ background: '#161b22', border: '1px solid #2b323c' }}
          formatter={(v) => (Array.isArray(v) ? v.map((x) => percent(Number(x))).join(' – ') : percent(Number(v)))}
          labelFormatter={(r) => `Round ${r}`}
        />
        {series.map((s, j) => (
          <Area key={`ci-${s.key}`} dataKey={`ci${j}`} name={`${s.key} 95% CI`} stroke="none" fill={s.color} fillOpacity={0.15} isAnimationActive={false} />
        ))}
        {series.map((s, j) => (
          <Line key={s.key} dataKey={`mean${j}`} name={s.key} stroke={s.color} strokeWidth={2} strokeDasharray={s.control ? '5 4' : undefined} dot={false} isAnimationActive={false} />
        ))}
      </ComposedChart>
    </ResponsiveContainer>
  )
}
