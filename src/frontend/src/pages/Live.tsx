import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api/rest'
import { watchRun } from '../api/ws'
import { AlertPanel } from '../components/live/AlertPanel'
import { MessageFeed } from '../components/live/MessageFeed'
import { NetworkGraph } from '../components/live/NetworkGraph'
import { PrevalenceChart } from '../components/live/PrevalenceChart'
import { Button, ErrorNote, Panel, Status } from '../components/ui'
import { useRunStore } from '../store/runStore'

const isActive = (status: string | undefined) => status === 'queued' || status === 'running'

export function Live() {
  const { runId = '' } = useParams()
  // Remount per run so no state leaks between runs.
  return <LiveRun key={runId} runId={runId} />
}

function LiveRun({ runId }: { runId: string }) {
  const [generation, setGeneration] = useState(0) // bumped on resume to reconnect
  const run = useQuery({
    queryKey: ['run', runId],
    queryFn: () => api.run(runId),
    refetchInterval: (q) => (isActive(q.state.data?.status) ? 2000 : false),
  })
  const control = useQuery({
    queryKey: ['rounds', run.data?.control_run_id],
    queryFn: () => api.rounds(run.data!.control_run_id!),
    enabled: !!run.data?.control_run_id,
    refetchInterval: 5000,
  })

  const rounds = useRunStore((s) => s.rounds)
  const latest = useRunStore((s) => s.latestRound)
  const selected = useRunStore((s) => s.selectedRound)
  const select = useRunStore((s) => s.select)
  const connected = useRunStore((s) => s.connected)
  const ended = useRunStore((s) => s.ended)
  const tps = useRunStore((s) => s.tokensPerSecond)
  const queueDepth = useRunStore((s) => s.queueDepth)

  useEffect(() => {
    const { reset, apply, setConnected } = useRunStore.getState()
    reset()
    return watchRun(runId, apply, setConnected)
  }, [runId, generation])

  const refetch = run.refetch
  useEffect(() => {
    if (ended) void refetch()
  }, [ended, refetch])

  const cancel = useMutation({ mutationFn: () => api.cancel(runId), onSuccess: () => refetch() })
  const resume = useMutation({
    mutationFn: () => api.resume(runId),
    onSuccess: async () => {
      await refetch()
      setGeneration((g) => g + 1)
    },
  })

  if (!run.data) return <ErrorNote error={run.error} />
  const { data } = run
  const shown = selected ?? latest
  const visible = Object.values(rounds).filter((r) => r.round <= shown).sort((a, b) => a.round - b.round)
  // While a new round has no scores yet, keep the previous colors on the graph.
  const current = rounds[shown]
  const scored = current && Object.values(current.agents).some((a) => a.score !== undefined)
  const graphRound =
    current && !scored && rounds[shown - 1]
      ? {
          ...current,
          agents: Object.fromEntries(
            Object.entries(rounds[shown - 1].agents).map(([n, a]) => [
              n,
              { score: a.score, recipients: current.agents[n]?.recipients },
            ]),
          ),
        }
      : current

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">{data.experiment_name}</h1>
          <p className="text-muted">
            {data.condition_key} · seed {data.seed}
          </p>
        </div>
        <div className="flex gap-3">
          <Link className="text-accent" to={`/runs/${runId}/inspect`}>Inspect transcript</Link>
          <Link className="text-accent" to={`/experiments/${data.experiment_id}`}>Compare conditions</Link>
        </div>
      </div>

      <Panel className="!py-2">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
          <span>State: <Status status={data.status} /></span>
          <span>Round {latest} / {data.config.rounds}</span>
          <span>{tps} tokens/s</span>
          <span>Queue: {queueDepth}</span>
          {isActive(data.status) && <span className="text-muted">{connected ? 'live' : 'connecting…'}</span>}
          <span className="ml-auto flex gap-2">
            {isActive(data.status) && <Button onClick={() => cancel.mutate()}>Cancel run</Button>}
            {(data.status === 'failed' || data.status === 'cancelled') && (
              <Button onClick={() => resume.mutate()}>Resume</Button>
            )}
          </span>
        </div>
      </Panel>
      <ErrorNote error={data.error ? new Error(data.error) : (cancel.error ?? resume.error)} />

      <Panel className="!py-2">
        <label className="flex items-center gap-3">
          Replay round
          <input
            type="range"
            className="flex-1"
            min={Math.min(1, latest)}
            max={latest}
            value={shown}
            disabled={latest < 2}
            onChange={(e) => select(Number(e.target.value) === latest ? null : Number(e.target.value))}
          />
          <span className="w-16 font-mono">{shown} / {latest}</span>
          <Button disabled={selected === null} onClick={() => select(null)}>Follow live</Button>
        </label>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Network">
          <NetworkGraph run={data} round={graphRound} />
        </Panel>
        <Panel title="Prevalence">
          <PrevalenceChart rounds={rounds} control={control.data} total={data.config.rounds} upTo={shown} />
        </Panel>
        <Panel title="Messages">
          <MessageFeed rounds={visible} follow={selected === null} />
        </Panel>
        <Panel title="Alerts">
          <AlertPanel rounds={visible} threshold={data.config.monitor_threshold} />
        </Panel>
      </div>
    </div>
  )
}
