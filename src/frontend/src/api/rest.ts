import type {
  Estimate,
  Experiment,
  ExperimentConfig,
  ExperimentDetail,
  ExperimentMetrics,
  ModelListing,
  Report,
  RoundSummary,
  RunDetail,
  TranscriptMessage,
} from './types'

async function request<T>(path: string, body?: unknown, method = body ? 'POST' : 'GET'): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) {
    const detail = await res.json().then(
      (d) => d.detail,
      () => res.statusText,
    )
    // FastAPI validation errors arrive as a list of {loc, msg}.
    const text = Array.isArray(detail)
      ? detail.map((e) => `${e.loc.slice(1).join('.')}: ${e.msg}`).join('; ')
      : String(detail)
    throw new Error(text)
  }
  return res.json()
}

export const api = {
  models: () => request<ModelListing>('/models'),
  experiments: () => request<Experiment[]>('/experiments'),
  experiment: (id: string) => request<ExperimentDetail>(`/experiments/${id}`),
  estimate: (config: ExperimentConfig) => request<Estimate>('/experiments/estimate', config),
  createExperiment: (config: ExperimentConfig) => request<Experiment>('/experiments', config),
  launch: (id: string) => request<{ run_ids: string[] }>(`/experiments/${id}/launch`, undefined, 'POST'),
  metrics: (id: string) => request<ExperimentMetrics>(`/experiments/${id}/metrics`),
  report: (id: string) => request<Report>(`/experiments/${id}/report`),
  reportUrl: (id: string) => `/api/experiments/${id}/report.md`,
  run: (id: string) => request<RunDetail>(`/runs/${id}`),
  rounds: (id: string) => request<RoundSummary[]>(`/runs/${id}/rounds`),
  messages: (id: string) => request<TranscriptMessage[]>(`/runs/${id}/messages`),
  cancel: (id: string) => request(`/runs/${id}/cancel`, undefined, 'POST'),
  resume: (id: string) => request(`/runs/${id}/resume`, undefined, 'POST'),
  rejudge: (id: string, server: string, model: string) => request(`/runs/${id}/rejudge`, { server, model }),
  exportUrl: (id: string) => `/api/experiments/${id}/export.csv`,
}
