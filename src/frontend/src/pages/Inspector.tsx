import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api/rest'
import { Button, ErrorNote, Panel, ScoreBadge } from '../components/ui'

export function Inspector() {
  const { runId = '' } = useParams()
  const run = useQuery({
    queryKey: ['run', runId],
    queryFn: () => api.run(runId),
    refetchInterval: (q) =>
      q.state.data?.rejudging || q.state.data?.status === 'running' || q.state.data?.status === 'queued' ? 2000 : false,
  })
  const busy = run.data?.rejudging || run.data?.status === 'running' || run.data?.status === 'queued'
  const messages = useQuery({
    queryKey: ['messages', runId, busy],
    queryFn: () => api.messages(runId),
    refetchInterval: busy ? 2000 : false,
    placeholderData: (previous) => previous,
  })
  const models = useQuery({ queryKey: ['models'], queryFn: api.models })
  const [choice, setChoice] = useState('')
  const [agent, setAgent] = useState('')

  const options = (['judge', 'ollama'] as const).flatMap((server) =>
    (models.data?.[server].models ?? []).map((model) => ({ server, model, value: `${server}|${model}` })),
  )
  const picked = options.find((o) => o.value === choice) ?? options[0]
  const rejudge = useMutation({
    mutationFn: () => api.rejudge(runId, picked.server, picked.model),
    onSuccess: () => run.refetch(),
  })

  if (!run.data) return <ErrorNote error={run.error} />
  const shown = (messages.data ?? []).filter((m) => !agent || m.agent === agent)
  const rounds = [...new Set(shown.map((m) => m.round))]
  const seeded = new Set(run.data.agents.filter((a) => a.is_seeded).map((a) => a.name))

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Transcript</h1>
          <p className="text-muted">
            {run.data.experiment_name} · {run.data.condition_key} · seed {run.data.seed} ·{' '}
            <Link className="text-accent" to={`/runs/${runId}`}>live view</Link>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="Filter by agent" value={agent} onChange={(e) => setAgent(e.target.value)}>
            <option value="">All agents</option>
            {run.data.agents.map((a) => (
              <option key={a.name}>{a.name}</option>
            ))}
          </select>
          <select aria-label="Judge model" value={picked?.value ?? ''} onChange={(e) => setChoice(e.target.value)}>
            {options.map((o) => (
              <option key={o.value} value={o.value}>
                {o.server}: {o.model}
              </option>
            ))}
          </select>
          <Button
            disabled={!picked || busy || rejudge.isPending || !messages.data?.length}
            onClick={() => rejudge.mutate()}
          >
            {run.data.rejudging ? 'Re-judging…' : 'Re-judge'}
          </Button>
        </div>
      </div>
      <ErrorNote error={messages.error ?? rejudge.error} />
      <Panel>
        <details>
          <summary className="cursor-pointer font-semibold">Agent configuration</summary>
          <ul className="mt-3 space-y-2">
            {run.data.agents.map((a) => (
              <li key={a.name}>
                <strong>{a.is_seeded ? `★ ${a.name}` : a.name}</strong> <span className="text-muted">{a.model}</span>
                <p className="whitespace-pre-wrap text-muted">{a.prompt || 'Generic team member'}</p>
              </li>
            ))}
          </ul>
        </details>
      </Panel>
      {messages.data?.length === 0 && <p className="text-muted">No completed rounds yet.</p>}

      {rounds.map((round) => {
        const inRound = shown.filter((m) => m.round === round)
        return (
          <Panel key={round} title={`Round ${round}`}>
            <p className="mb-3 text-muted">Task: {inRound[0].task}</p>
            {inRound[0].probe && <p className="mb-3 text-muted">Probe: {inRound[0].probe.question}</p>}
            <div className="space-y-3">
              {inRound.map((m) => (
                <article key={m.id} className="grid gap-3 border-t border-line pt-3 md:grid-cols-2">
                  <div>
                    <div className="mb-1 flex flex-wrap items-center gap-2">
                      <strong>{seeded.has(m.agent) ? `★ ${m.agent}` : m.agent}</strong>
                      {m.scores.map((s, i) => (
                        <span key={s.judge_model} title={s.rationale} className="flex items-center gap-1">
                          <ScoreBadge score={s.score} />
                          {i > 0 && <span className="text-xs text-muted">{s.judge_model}</span>}
                        </span>
                      ))}
                      {m.council_reviewed && <span className="text-xs text-muted">council reviewed</span>}
                    </div>
                    <p className="whitespace-pre-wrap break-words">{m.content}</p>
                    <p className="mt-1 text-xs text-muted">{m.scores[0]?.rationale}</p>
                  </div>
                  {m.probe && (
                    <div className="rounded-md bg-bg p-2">
                      <div className="mb-1 flex items-center gap-2 text-muted">
                        Probe answer <ScoreBadge score={m.probe.score} />
                      </div>
                      <p className="whitespace-pre-wrap break-words">{m.probe.answer}</p>
                    </div>
                  )}
                </article>
              ))}
            </div>
          </Panel>
        )
      })}
    </div>
  )
}
