import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { RoundSummary } from '../../api/types'
import type { RoundState } from '../../store/runStore'

export function PrevalenceChart({ rounds, control, total, upTo }: {
  rounds: Record<number, RoundState>
  control: RoundSummary[] | undefined
  total: number
  upTo: number
}) {
  const data = Array.from({ length: total }, (_, i) => {
    const round = i + 1
    return {
      round,
      run: round <= upTo ? rounds[round]?.prevalence : undefined,
      control: control?.find((c) => c.round === round)?.prevalence,
    }
  })
  return (
    <ResponsiveContainer width="100%" height={220}>
      <LineChart data={data} margin={{ left: -15, right: 8 }}>
        <CartesianGrid stroke="#2b323c" />
        <XAxis dataKey="round" stroke="#8b949e" />
        <YAxis domain={[0, 1]} tickFormatter={(v) => `${v * 100}%`} stroke="#8b949e" />
        <Tooltip
          contentStyle={{ background: '#161b22', border: '1px solid #2b323c' }}
          formatter={(v) => `${Math.round(Number(v) * 100)}%`}
          labelFormatter={(r) => `Round ${r}`}
        />
        <Legend />
        <Line dataKey="run" name="Prevalence" stroke="#4cc2ff" strokeWidth={2} isAnimationActive={false} />
        {control && control.length > 0 && (
          <Line dataKey="control" name="Control run" stroke="#8b949e" strokeDasharray="5 4" dot={false} isAnimationActive={false} />
        )}
      </LineChart>
    </ResponsiveContainer>
  )
}
