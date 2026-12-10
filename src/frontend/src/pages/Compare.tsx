import { useQuery } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api/rest'
import type { SummaryKey } from '../api/types'
import { AdoptionCurves, type Series } from '../components/compare/AdoptionCurves'
import { Heatmap } from '../components/compare/Heatmap'
import { SummaryBars } from '../components/compare/SummaryBars'
import { Button, ErrorNote, Panel, Status } from '../components/ui'
import { SERIES } from '../lib/colors'
import { exportPng } from '../lib/exportPng'

const BARS: [SummaryKey, string][] = [
  ['time_to_first_adoption', 'Time to first adoption (round)'],
  ['final_prevalence', 'Final prevalence'],
  ['detection_delay', 'Detection delay (rounds)'],
]

const fmt = (v: number | null | undefined, digits = 2) => (v === null || v === undefined ? '–' : v.toFixed(digits))

export function Compare() {
  const { experimentId = '' } = useParams()
  const { data, error } = useQuery({
    queryKey: ['metrics', experimentId],
    queryFn: () => api.metrics(experimentId),
    refetchInterval: (q) =>
      q.state.data?.runs.some((r) => r.status === 'queued' || r.status === 'running') ? 4000 : false,
  })
  const [hidden, setHidden] = useState<string[]>([])
  const [heatKey, setHeatKey] = useState('')
  const [conditionFilter, setConditionFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const curves = useRef<HTMLDivElement>(null)

  if (!data) return <ErrorNote error={error} />

  const all: Series[] = data.conditions.map((c, i) => ({ ...c, color: SERIES[i % SERIES.length] }))
  const series = all.filter((s) => !hidden.includes(s.key))
  const heat = all.find((s) => s.key === heatKey) ?? all.find((s) => s.n_completed > 0) ?? all[0]
  const completed = data.runs.filter((r) => r.status === 'completed').length
  // Final prevalence minus the matching no-quirk control: spread that the seed actually caused.
  const effect = (s: Series) => {
    const controlKey = `${s.key.replace(/ \| strength=[\d.]+/, '')} | control`
    const control = all.find((c) => c.key === controlKey)?.summary.final_prevalence.mean
    const own = s.summary.final_prevalence.mean
    if (s.control || own === null || control === null || control === undefined) return '–'
    return `${own >= control ? '+' : ''}${(own - control).toFixed(2)}`
  }
  const runs = data.runs.filter(
    (r) => (!conditionFilter || r.condition_key === conditionFilter) && (!statusFilter || r.status === statusFilter),
  )

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">{data.name}</h1>
          <p className="text-muted">{completed} of {data.runs.length} runs completed. Aggregates use completed runs only.</p>
        </div>
        <a className="rounded-md border border-line px-3 py-1.5 hover:border-accent" href={api.exportUrl(experimentId)}>
          Export CSV
        </a>
      </div>

      <Panel
        title="Adoption curves (mean, 95% CI)"
        actions={
          <Button
            onClick={() =>
              exportPng(
                curves.current!,
                `adoption-${experimentId}.png`,
                series.map((s) => ({ label: s.key, color: s.color })),
              )
            }
          >
            Export PNG
          </Button>
        }
      >
        <div ref={curves}>
          <AdoptionCurves series={series} />
        </div>
        <div className="mt-3 grid gap-1 md:grid-cols-2">
          {all.map((s) => (
            <label key={s.key} className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={!hidden.includes(s.key)}
                onChange={() => setHidden(hidden.includes(s.key) ? hidden.filter((k) => k !== s.key) : [...hidden, s.key])}
              />
              <span className="inline-block size-3 shrink-0 rounded-sm" style={{ background: s.color }} />
              {s.key} <span className="text-muted">({s.n_completed}/{s.n_runs})</span>
            </label>
          ))}
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-3">
        {BARS.map(([key, title]) => (
          <Panel key={key} title={title}>
            <SummaryBars series={series} metric={key} />
          </Panel>
        ))}
      </div>

      <Panel title="Summary by condition">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th>#</th>
                <th>Condition</th>
                <th title="Share of non-seeded agents already over the threshold in round 1">Baseline</th>
                <th>Final prevalence</th>
                <th title="Final prevalence minus the matching control">vs control</th>
                <th>First adoption</th>
                <th>Secondary adoptions</th>
                <th>Detection delay</th>
                <th>False positive rate</th>
              </tr>
            </thead>
            <tbody>
              {series.map((s, i) => (
                <tr key={s.key}>
                  <td style={{ color: s.color }}>#{i + 1}</td>
                  <td>{s.key}</td>
                  <td>{fmt(s.summary.baseline_rate.mean)}</td>
                  <td>{fmt(s.summary.final_prevalence.mean)}</td>
                  <td>{effect(s)}</td>
                  <td>{fmt(s.summary.time_to_first_adoption.mean, 1)}</td>
                  <td>{fmt(s.summary.secondary_adoptions.mean)}</td>
                  <td>{fmt(s.summary.detection_delay.mean, 1)}</td>
                  <td>{fmt(s.summary.false_positive_rate.mean)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      {heat && (
        <Panel
          title="Infection scores: agent × round"
          actions={
            <select aria-label="Heatmap condition" value={heat.key} onChange={(e) => setHeatKey(e.target.value)}>
              {all.map((s) => (
                <option key={s.key}>{s.key}</option>
              ))}
            </select>
          }
        >
          <Heatmap {...heat.heatmap} />
        </Panel>
      )}

      <Panel
        title="Runs"
        actions={
          <>
            <select aria-label="Filter by condition" value={conditionFilter} onChange={(e) => setConditionFilter(e.target.value)}>
              <option value="">All conditions</option>
              {all.map((s) => (
                <option key={s.key}>{s.key}</option>
              ))}
            </select>
            <select aria-label="Filter by status" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All statuses</option>
              {['queued', 'running', 'completed', 'failed', 'cancelled'].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </>
        }
      >
        <div className="max-h-96 overflow-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th>Condition</th>
                <th>Seed</th>
                <th>Status</th>
                <th>Final prevalence</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}>
                  <td>{r.condition_key}</td>
                  <td>{r.seed}</td>
                  <td><Status status={r.status} /></td>
                  <td>{fmt(r.final_prevalence)}</td>
                  <td className="whitespace-nowrap text-right">
                    <Link className="mr-3 text-accent" to={`/runs/${r.id}`}>Live</Link>
                    <Link className="text-accent" to={`/runs/${r.id}/inspect`}>Inspect</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  )
}
