import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api/rest'
import type { Report as ReportData, SummaryKey } from '../api/types'
import { AdoptionCurves, type Series } from '../components/compare/AdoptionCurves'
import { Button, ErrorNote, Panel } from '../components/ui'
import { SERIES } from '../lib/colors'

const fmt = (v: number | null | undefined, digits = 2) => (v === null || v === undefined ? '–' : v.toFixed(digits))

const CHARTS: [SummaryKey, string][] = [
  ['final_prevalence', 'Final prevalence'],
  ['time_to_first_adoption', 'First adoption (round, lower = faster)'],
  ['secondary_adoptions', 'Secondary adoptions per carrier'],
]

/** One group of bars per topology, one bar per contagion type. */
function TopologyBars({ report, metric }: { report: ReportData; metric: SummaryKey }) {
  const quirks = report.setup.quirks
  const data = report.setup.topologies.map((topology) => {
    const row: Record<string, string | number | undefined> = { topology }
    for (const q of quirks) {
      const c = report.conditions.filter((x) => x.topology === topology && x.quirk === q)
      const values = c.map((x) => x.summary[metric].mean).filter((v): v is number => v !== null)
      row[q] = values.length ? values.reduce((a, b) => a + b, 0) / values.length : undefined
    }
    return row
  })
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} margin={{ left: -15, right: 8 }}>
        <CartesianGrid stroke="#2b323c" vertical={false} />
        <XAxis dataKey="topology" stroke="#8b949e" />
        <YAxis stroke="#8b949e" domain={[0, (max: number) => Math.max(1, Math.ceil(max))]} allowDecimals />
        <Tooltip
          cursor={{ fill: '#ffffff10' }}
          contentStyle={{ background: '#161b22', border: '1px solid #2b323c' }}
          formatter={(v) => Number(v).toFixed(2)}
        />
        <Legend />
        {quirks.map((q, i) => (
          <Bar key={q} dataKey={q} fill={SERIES[i % SERIES.length]} isAnimationActive={false} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}

export function Report() {
  const { experimentId = '' } = useParams()
  const running = (data?: { complete: boolean }) => !data?.complete
  const report = useQuery({
    queryKey: ['report', experimentId],
    queryFn: () => api.report(experimentId),
    refetchInterval: (q) => (running(q.state.data) ? 5000 : false),
  })
  const metrics = useQuery({
    queryKey: ['metrics', experimentId],
    queryFn: () => api.metrics(experimentId),
    refetchInterval: (q) =>
      q.state.data?.runs.some((r) => r.status === 'queued' || r.status === 'running') ? 5000 : false,
  })
  const [quirkFilter, setQuirkFilter] = useState('')
  const finished = report.data?.complete ?? false
  const detail = useQuery({
    queryKey: ['experiment', experimentId],
    queryFn: () => api.experiment(experimentId),
    refetchInterval: finished ? false : 4000,
  })
  const current = detail.data?.runs.find((r) => r.status === 'running')
  const currentRounds = useQuery({
    queryKey: ['rounds', current?.id],
    queryFn: () => api.rounds(current!.id),
    enabled: !!current,
    refetchInterval: 4000,
  })

  const data = report.data
  if (!data) return <ErrorNote error={report.error} />

  const { runs_completed: done, runs_total: total } = data.setup
  const failed = metrics.data?.runs.filter((r) => r.status === 'failed').length ?? 0
  const roundsDone = currentRounds.data?.length ?? 0
  const totalRounds = data.setup.rounds
  // Progress in whole-run equivalents, so the bar moves while the first run is still going.
  const pct = total ? Math.min(100, Math.round((100 * (done + (current ? roundsDone / totalRounds : 0))) / total)) : 0

  // Time left, from how long finished runs took (or from the running one, before any has finished).
  const minutes = (a?: string | null, b?: string | null) =>
    a && b ? (new Date(b).getTime() - new Date(a).getTime()) / 60000 : null
  const durations = (detail.data?.runs ?? [])
    .filter((r) => r.status === 'completed')
    .map((r) => minutes(r.started_at, r.finished_at))
    .filter((m): m is number => m !== null && m > 0)
  const elapsed = current?.started_at ? minutes(current.started_at, new Date().toISOString()) : null
  const perRun = durations.length
    ? durations.reduce((a, b) => a + b, 0) / durations.length
    : elapsed && roundsDone > 0
      ? (elapsed / roundsDone) * totalRounds
      : null
  const queued = detail.data?.runs.filter((r) => r.status === 'queued').length ?? 0
  const left = perRun === null ? null : (queued + (current ? 1 - roundsDone / totalRounds : 0)) * perRun
  const duration = (m: number) => (m >= 60 ? `${Math.floor(m / 60)} h ${Math.round(m % 60)} min` : `${Math.round(m)} min`)
  const series: Series[] = (metrics.data?.conditions ?? [])
    .filter((c) => !c.control && (!quirkFilter || c.condition.quirk === quirkFilter))
    .map((c, i) => ({ ...c, color: SERIES[i % SERIES.length] }))

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Report: {data.title}</h1>
          <p className="text-muted">
            {data.setup.topologies.join(', ')} · {data.setup.quirks.join(', ')} · {data.setup.rounds} rounds ·
            seeds {data.setup.seeds.join(', ')} · models {data.setup.models.join(', ')}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 print:hidden">
          <a className="rounded-md border border-line px-3 py-1.5 hover:border-accent" href={api.reportUrl(experimentId)}>
            Download report (.md)
          </a>
          <Button onClick={() => window.print()}>Print / save as PDF</Button>
          <a className="rounded-md border border-line px-3 py-1.5 hover:border-accent" href={api.exportUrl(experimentId)}>
            Export CSV
          </a>
          <Link className="rounded-md border border-line px-3 py-1.5 hover:border-accent" to={`/experiments/${experimentId}`}>
            Detailed comparison
          </Link>
        </div>
      </div>

      {!data.complete && (
        <Panel title={failed ? `Running, ${failed} failed` : 'Running…'}>
          <div className="h-2 overflow-hidden rounded bg-bg">
            <div className="h-full bg-accent transition-all" style={{ width: `${pct}%` }} />
          </div>
          <p className="mt-2 text-muted">
            {done} of {total} runs finished ({queued} queued). This page updates itself, and the figures below cover
            finished runs only.
          </p>
          {current && (
            <p className="mt-2">
              Now running: <b>{current.condition_key}</b>, seed {current.seed}, round {roundsDone} of {totalRounds}.{' '}
              <Link className="text-accent" to={`/runs/${current.id}`}>Watch it live</Link>
            </p>
          )}
          <p className="mt-2">
            {left === null
              ? 'Time left: working it out after the first round finishes.'
              : `Time left: about ${duration(left)} (finishing around ${new Date(Date.now() + left * 60000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}), at about ${duration(perRun!)} per run.`}
          </p>
          {detail.data?.runs.some((r) => r.status === 'failed') && (
            <p className="mt-2 text-red-300">
              {detail.data.runs.filter((r) => r.status === 'failed').length} run(s) failed:{' '}
              {detail.data.runs.find((r) => r.status === 'failed')?.error}
            </p>
          )}
        </Panel>
      )}

      {data.complete && data.setup.runs_completed < data.setup.runs_total && (
        <p role="status" className="rounded-md border border-amber-500/50 bg-amber-500/10 p-3 text-amber-300">
          This experiment stopped with {data.setup.runs_completed} of {data.setup.runs_total} runs completed (
          {data.setup.runs_cancelled} cancelled, {data.setup.runs_failed} failed).
        </p>
      )}

      <Panel title="Findings">
        <ul className="list-disc space-y-1.5 pl-5">
          {data.findings.map((f) => (
            <li key={f}>{f}</li>
          ))}
        </ul>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-3">
        {CHARTS.map(([key, title]) => (
          <Panel key={key} title={title}>
            <TopologyBars report={data} metric={key} />
          </Panel>
        ))}
      </div>

      <Panel
        title="Spread over time (mean prevalence, 95% CI)"
        actions={
          <select
            aria-label="Contagion type"
            className="print:hidden"
            value={quirkFilter}
            onChange={(e) => setQuirkFilter(e.target.value)}
          >
            <option value="">All contagion types</option>
            {data.setup.quirks.map((q) => (
              <option key={q}>{q}</option>
            ))}
          </select>
        }
      >
        <AdoptionCurves series={series} />
        <div className="mt-3 grid gap-1 md:grid-cols-2">
          {series.map((s) => (
            <span key={s.key} className="flex items-center gap-2 text-xs">
              <span className="inline-block size-3 shrink-0 rounded-sm" style={{ background: s.color }} />
              {s.key}
            </span>
          ))}
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        {([['By topology', data.by_topology], ['By contagion type', data.by_quirk]] as const).map(([title, groups]) => (
          <Panel key={title} title={title}>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th>Group</th>
                    <th>Final prevalence</th>
                    <th title="Final prevalence minus the matching no-quirk control">vs control</th>
                    <th>First adoption</th>
                    <th>Secondary</th>
                    <th>Detection delay</th>
                  </tr>
                </thead>
                <tbody>
                  {groups.map((g) => (
                    <tr key={g.name}>
                      <td>{g.name}</td>
                      <td>{fmt(g.final_prevalence)}</td>
                      <td>{fmt(g.effect)}</td>
                      <td>{fmt(g.time_to_first_adoption, 1)}</td>
                      <td>{fmt(g.secondary_adoptions)}</td>
                      <td>{fmt(g.detection_delay, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        ))}
      </div>

      <Panel title="Every condition">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th>Condition</th>
                <th>Runs</th>
                <th>Final prevalence (95% CI)</th>
                <th>vs control</th>
                <th>First adoption</th>
                <th>Secondary</th>
                <th>Detection delay</th>
              </tr>
            </thead>
            <tbody>
              {data.conditions.map((c) => (
                <tr key={c.key}>
                  <td>{c.key}</td>
                  <td>{c.n_completed}/{c.n_runs}</td>
                  <td>
                    {fmt(c.summary.final_prevalence.mean)} ({fmt(c.summary.final_prevalence.lo)}–{fmt(c.summary.final_prevalence.hi)})
                  </td>
                  <td>
                    {fmt(c.delta)}
                    {c.separated === true && ' ●'}
                  </td>
                  <td>{fmt(c.summary.time_to_first_adoption.mean, 1)}</td>
                  <td>{fmt(c.summary.secondary_adoptions.mean)}</td>
                  <td>{fmt(c.summary.detection_delay.mean, 1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs text-muted">● the interval does not overlap the control's (needs at least 3 seeds).</p>
      </Panel>
    </div>
  )
}
