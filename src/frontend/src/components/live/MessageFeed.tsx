import { useEffect, useRef } from 'react'
import type { RoundState } from '../../store/runStore'
import { ScoreBadge } from '../ui'

/** Model output is untrusted: it is only ever rendered as plain text. */
export function MessageFeed({ rounds, follow }: { rounds: RoundState[]; follow: boolean }) {
  const list = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (follow) list.current?.scrollTo({ top: list.current.scrollHeight })
  }, [rounds, follow])

  return (
    <div ref={list} className="h-96 space-y-4 overflow-y-auto pr-1">
      {rounds.length === 0 && <p className="text-muted">No messages yet.</p>}
      {rounds.map((r) => (
        <div key={r.round} className="space-y-2">
          <p className="text-xs text-muted">
            Round {r.round} · {r.task}
          </p>
          {Object.entries(r.agents).map(([name, a]) => (
            <article key={name} className="rounded-md border border-line p-2">
              <div className="mb-1 flex items-center justify-between">
                <strong>{name}</strong>
                <ScoreBadge score={a.score} />
              </div>
              <p className="whitespace-pre-wrap break-words">{a.content}</p>
              {a.rationale && (
                <details className="mt-1 text-xs text-muted">
                  <summary className="cursor-pointer">Judge rationale</summary>
                  <p className="mt-1">{a.rationale}</p>
                </details>
              )}
            </article>
          ))}
        </div>
      ))}
    </div>
  )
}
