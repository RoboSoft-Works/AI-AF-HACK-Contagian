import { Bar, BarChart, CartesianGrid, Cell, ErrorBar, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { SummaryKey } from '../../api/types'
import type { Series } from './AdoptionCurves'

/** One bar per condition (numbered to match the legend) with 95% CI whiskers. */
export function SummaryBars({ series, metric }: { series: Series[]; metric: SummaryKey }) {
  const data = series.map((s, i) => {
    const { mean, lo, hi, n } = s.summary[metric]
    return {
      label: `#${i + 1}`,
      key: s.key,
      color: s.color,
      n,
      mean: mean ?? undefined,
      error: mean === null ? undefined : [mean - lo!, hi! - mean],
    }
  })
  if (data.every((d) => d.mean === undefined)) {
    return <p className="flex h-48 items-center justify-center text-muted">No data yet.</p>
  }
  return (
    <ResponsiveContainer width="100%" height={192}>
      <BarChart data={data} margin={{ left: -20, right: 8 }}>
        <CartesianGrid stroke="#2b323c" vertical={false} />
        <XAxis dataKey="label" stroke="#8b949e" />
        {/* Bars must start at zero, including for negative detection delays. */}
        <YAxis stroke="#8b949e" domain={[(min: number) => Math.min(0, Math.floor(min)), (max: number) => Math.max(0, max)]} />
        <Tooltip
          cursor={{ fill: '#ffffff10' }}
          contentStyle={{ background: '#161b22', border: '1px solid #2b323c' }}
          formatter={(v) => Number(v).toFixed(2)}
          labelFormatter={(_, p) => (p[0] ? `${p[0].payload.key} (n=${p[0].payload.n})` : '')}
        />
        <Bar dataKey="mean" name="Mean" isAnimationActive={false}>
          {data.map((d) => (
            <Cell key={d.key} fill={d.color} />
          ))}
          <ErrorBar dataKey="error" stroke="#e6edf3" width={4} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
