import { scoreColor } from '../../lib/colors'

export function Heatmap({ agents, scores }: { agents: string[]; scores: number[][] }) {
  if (!scores.length) return <p className="text-muted">No completed runs for this condition yet.</p>
  return (
    <div className="overflow-x-auto">
      <table className="border-separate border-spacing-1 text-xs">
        <thead>
          <tr>
            <th>Agent \ Round</th>
            {scores[0].map((_, i) => (
              <th key={i} className="text-center">{i + 1}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {agents.map((agent, row) => (
            <tr key={agent}>
              <th>{agent}</th>
              {scores[row].map((s, i) => (
                <td
                  key={i}
                  title={`${agent}, round ${i + 1}: ${s.toFixed(2)}`}
                  className="h-8 min-w-10 rounded border-0 text-center text-black"
                  style={{ background: scoreColor(s) }}
                >
                  {s.toFixed(1)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
