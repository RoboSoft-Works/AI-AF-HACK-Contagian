import type { ButtonHTMLAttributes, ReactNode } from 'react'
import type { RunStatus } from '../../api/types'
import { scoreColor } from '../../lib/colors'

export function Panel({ title, actions, children, className = '' }: {
  title?: string
  actions?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={`min-w-0 rounded-lg border border-line bg-panel p-4 ${className}`}>
      {(title || actions) && (
        <header className="mb-3 flex items-center justify-between gap-3">
          <h2 className="font-semibold">{title}</h2>
          <div className="flex gap-2">{actions}</div>
        </header>
      )}
      {children}
    </section>
  )
}

export function Button({ primary, className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & {
  primary?: boolean
}) {
  const look = primary
    ? 'bg-accent font-semibold text-bg hover:bg-accent/90'
    : 'border border-line hover:border-accent hover:text-accent'
  return (
    <button
      type="button"
      {...props}
      className={`rounded-md px-3 py-1.5 transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${look} ${className}`}
    />
  )
}

export function ScoreBadge({ score }: { score: number | undefined }) {
  if (score === undefined) return <span className="text-muted" aria-label="score pending">…</span>
  return (
    <span
      className="rounded px-1.5 py-0.5 font-mono text-xs text-black"
      style={{ background: scoreColor(score) }}
      title={`Quirk score: ${score.toFixed(2)}`}
      aria-label={`Quirk score ${score.toFixed(2)}`}
    >
      {score.toFixed(2)}
    </span>
  )
}

const STATUS_COLORS: Record<RunStatus, string> = {
  queued: 'text-muted',
  running: 'text-accent',
  completed: 'text-green-400',
  failed: 'text-red-400',
  cancelled: 'text-amber-400',
}

const STATUS_DOTS: Record<RunStatus, string> = {
  queued: 'bg-muted',
  running: 'bg-accent animate-pulse',
  completed: 'bg-green-400',
  failed: 'bg-red-400',
  cancelled: 'bg-amber-400',
}

export function Status({ status }: { status: RunStatus }) {
  return (
    <span className={`inline-flex items-center gap-1.5 ${STATUS_COLORS[status]}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${STATUS_DOTS[status]}`} aria-hidden="true" />
      {status}
    </span>
  )
}

export function ErrorNote({ error }: { error: Error | null }) {
  return error ? (
    <p role="alert" className="rounded-md border border-red-500/50 bg-red-500/10 p-3 text-red-300">
      {error.message}
    </p>
  ) : null
}
