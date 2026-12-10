import type { RoundState } from '../../store/runStore'

/** Monitor flags next to true adoptions, so detection lag is visible. */
export function AlertPanel({ rounds, threshold }: { rounds: RoundState[]; threshold: number }) {
  const seen = new Set<string>()
  const items = rounds.flatMap((r) => {
    const adopted = (r.adopters ?? []).filter((a) => !seen.has(a))
    adopted.forEach((a) => seen.add(a))
    return [
      ...adopted.map((agent) => (
        <li key={`${r.round}-adopt-${agent}`} className="border-l-2 border-red-400 pl-2">
          <span className="text-muted">R{r.round}</span> <strong>{agent}</strong> adopted the quirk (ground truth)
        </li>
      )),
      ...Object.entries(r.flags).map(([agent, f]) => (
        <li
          key={`${r.round}-flag-${agent}`}
          className={`border-l-2 pl-2 ${f.confidence >= threshold ? 'border-yellow-300' : 'border-line opacity-60'}`}
        >
          <span className="text-muted">R{r.round}</span> Monitor flagged <strong>{agent}</strong>{' '}
          <span className="font-mono">{Math.round(f.confidence * 100)}%</span>
          <p className="text-xs text-muted">{f.reason}</p>
        </li>
      )),
    ]
  })

  return (
    <ul className="h-96 space-y-2 overflow-y-auto">
      {items.length ? items.reverse() : <li className="text-muted">No flags or adoptions yet.</li>}
    </ul>
  )
}
