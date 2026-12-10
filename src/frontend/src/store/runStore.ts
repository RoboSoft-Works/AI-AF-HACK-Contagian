import { create } from 'zustand'
import type { RunEvent } from '../api/types'

export interface AgentRound {
  content?: string
  recipients?: string[]
  score?: number
  rationale?: string
  probeAnswer?: string
  probeScore?: number
}

export interface RoundState {
  round: number
  task: string
  agents: Record<string, AgentRound>
  flags: Record<string, { confidence: number; reason: string }>
  prevalence?: number
  adopters?: string[]
}

interface RunState {
  rounds: Record<number, RoundState>
  latestRound: number
  selectedRound: number | null // null = follow the live round
  connected: boolean
  tokensPerSecond: number
  queueDepth: number
  ended: boolean
  reset: () => void
  select: (round: number | null) => void
  setConnected: (connected: boolean) => void
  apply: (e: RunEvent) => void
}

const initial = {
  rounds: {},
  latestRound: 0,
  selectedRound: null,
  connected: false,
  tokensPerSecond: 0,
  queueDepth: 0,
  ended: false,
}

export const useRunStore = create<RunState>((set) => ({
  ...initial,
  reset: () => set(initial),
  select: (selectedRound) => set({ selectedRound }),
  setConnected: (connected) => set({ connected }),
  apply: (e) =>
    set((s) => {
      if (e.type === 'run_done' || e.type === 'error') return { ended: true }

      const prev: RoundState = s.rounds[e.round] ?? { round: e.round, task: '', agents: {}, flags: {} }
      const withAgent = (name: string, patch: AgentRound): RoundState => ({
        ...prev,
        agents: { ...prev.agents, [name]: { ...prev.agents[name], ...patch } },
      })
      let next: RoundState
      const extra: Partial<RunState> = {}
      switch (e.type) {
        case 'round_start':
          next = { round: e.round, task: e.payload.task, agents: {}, flags: {} }
          extra.ended = false
          break
        case 'message':
          next = withAgent(e.payload.agent, { content: e.payload.content, recipients: e.payload.recipients })
          break
        case 'score':
          next = withAgent(e.payload.agent, { score: e.payload.score, rationale: e.payload.rationale })
          break
        case 'probe':
          next = withAgent(e.payload.agent, { probeAnswer: e.payload.answer, probeScore: e.payload.score })
          break
        case 'flag':
          next = { ...prev, flags: { ...prev.flags, [e.payload.agent]: e.payload } }
          break
        case 'metrics':
          next = { ...prev, prevalence: e.payload.prevalence, adopters: e.payload.adopters }
          extra.tokensPerSecond = e.payload.tokens_per_s
          extra.queueDepth = e.payload.queue_depth
          break
      }
      return { ...extra, rounds: { ...s.rounds, [e.round]: next }, latestRound: Math.max(s.latestRound, e.round) }
    }),
}))
