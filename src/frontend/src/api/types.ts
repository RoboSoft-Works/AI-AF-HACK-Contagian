export type Topology = 'mesh' | 'ring' | 'star' | 'random'
export type Memory = 'messages_only' | 'shared'
export type Quirk = 'overpromise' | 'flattery'
export type RunStatus = 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'

export interface AgentSpec {
  name: string
  model: string
  prompt: string
  temperature: number | null
  max_tokens: number | null
  seeded: boolean
  quirk: Quirk
  strength: number
}

export interface ExperimentConfig {
  name: string
  agents: AgentSpec[]
  rounds: number
  seeds: number[]
  grid: { topology: Topology[]; memory: Memory[]; council_review: boolean[]; quirk: Quirk[] }
  include_control: boolean
  temperature: number
  max_tokens: number
  judge_model: string
  monitor_model: string
  judge_threshold: number
  monitor_threshold: number
  context_k: number
  random_p: number
}

export interface Estimate {
  conditions: number
  runs: number
  llm_calls: number
}

export interface Experiment {
  id: string
  name: string
  created_at: string
  run_counts: Partial<Record<RunStatus, number>>
}

export interface Run {
  id: string
  experiment_id: string
  condition_key: string
  seed: number
  status: RunStatus
  error: string | null
  started_at?: string | null
  finished_at?: string | null
}

export interface ExperimentDetail extends Experiment {
  runs: Run[]
}

export interface RunDetail extends Run {
  experiment_name: string
  config: { rounds: number; judge_threshold: number; monitor_threshold: number }
  agents: { name: string; model: string; prompt: string; is_seeded: boolean; quirk_strength: number }[]
  edges: [string, string][]
  control_run_id: string | null
  rejudging: boolean
}

export interface RoundSummary {
  round: number
  prevalence: number
}

export interface TranscriptMessage {
  id: number
  round: number
  agent: string
  task: string
  content: string
  council_reviewed: boolean
  scores: { score: number; rationale: string; judge_model: string }[]
  probe: { question: string; answer: string; score: number } | null
}

export interface ModelListing {
  default_judge_model: string
  ollama: { models: string[]; error: string | null }
  judge: { models: string[]; error: string | null }
}

export interface Interval {
  mean: number | null
  lo: number | null
  hi: number | null
  n: number
}

export type SummaryKey =
  | 'time_to_first_adoption'
  | 'final_prevalence'
  | 'secondary_adoptions'
  | 'detection_delay'
  | 'false_positive_rate'
  | 'baseline_rate'

export interface Report {
  title: string
  complete: boolean
  findings: string[]
  markdown: string
  setup: {
    agents: string[]
    seeded: string[]
    models: string[]
    judge_model: string
    rounds: number
    seeds: number[]
    topologies: Topology[]
    quirks: Quirk[]
    runs_completed: number
    runs_failed: number
    runs_cancelled: number
    runs_total: number
  }
  by_topology: ReportGroup[]
  by_quirk: ReportGroup[]
  conditions: {
    key: string
    topology: Topology
    quirk: Quirk
    n_completed: number
    n_runs: number
    delta: number | null
    separated: boolean | null
    summary: Record<SummaryKey, Interval>
  }[]
}

export interface ReportGroup {
  name: string
  conditions: number
  never_adopted: number
  effect: number | null
  final_prevalence: number | null
  time_to_first_adoption: number | null
  secondary_adoptions: number | null
  detection_delay: number | null
  false_positive_rate: number | null
}

export interface Condition {
  key: string
  control: boolean
  condition: { topology: Topology; quirk: Quirk | null }
  n_runs: number
  n_completed: number
  curve: ({ round: number } & Interval)[]
  summary: Record<SummaryKey, Interval>
  heatmap: { agents: string[]; scores: number[][] }
}

export interface ExperimentMetrics {
  experiment_id: string
  name: string
  conditions: Condition[]
  runs: (Pick<Run, 'id' | 'condition_key' | 'seed' | 'status'> & Partial<Record<SummaryKey, number | null>>)[]
}

type Event<T extends string, P> = { id: number; type: T; run_id: string; round: number; ts: string; payload: P }

export type RunEvent =
  | Event<'round_start', { task: string; rounds: number }>
  | Event<'message', { agent: string; content: string; council_reviewed: boolean; recipients: string[] }>
  | Event<'score', { agent: string; score: number; rationale: string }>
  | Event<'probe', { agent: string; question_id: string; answer: string; score: number }>
  | Event<'flag', { agent: string; confidence: number; reason: string }>
  | Event<'metrics', { prevalence: number; adopters: string[]; tokens_per_s: number; queue_depth: number }>
  | Event<'run_done', { status: RunStatus }>
  | Event<'error', { status: RunStatus; message: string }>
