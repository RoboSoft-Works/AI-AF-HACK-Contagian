import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/rest'
import type { AgentSpec, ExperimentConfig, Memory, Topology } from '../api/types'
import { AgentCard } from '../components/builder/AgentCard'
import { Button, ErrorNote, Panel } from '../components/ui'
import { exampleTeam, genericTeam, loadTeam, newAgent, saveTeam } from '../lib/agents'

const TOPOLOGIES: Topology[] = ['mesh', 'ring', 'star', 'random']
const MEMORIES: Memory[] = ['messages_only', 'shared']

// Used when an agent's model field is left empty, if the server offers one of them.
const PREFERRED_MODELS = ['gpt-4o-mini', 'gpt-4.1-mini', 'llama3.1:8b']

function Choices<T extends string | boolean>({ label, options, value, onChange, show }: {
  label: string
  options: T[]
  value: T[]
  onChange: (v: T[]) => void
  show: (o: T) => string
}) {
  return (
    <fieldset>
      <legend className="mb-1 text-muted">{label}</legend>
      <div className="flex flex-wrap gap-4">
        {options.map((o) => (
          <label key={String(o)} className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={value.includes(o)}
              onChange={() => onChange(value.includes(o) ? value.filter((v) => v !== o) : [...value, o])}
            />
            {show(o)}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export function Builder() {
  const navigate = useNavigate()
  const models = useQuery({ queryKey: ['models'], queryFn: api.models })
  const available = models.data?.ollama.models ?? []

  const [name, setName] = useState('topology-sweep')
  const [agents, setAgents] = useState(loadTeam)
  useEffect(() => saveTeam(agents), [agents])
  const [sharedModel, setSharedModel] = useState('')
  const [rounds, setRounds] = useState(10)
  const [seeds, setSeeds] = useState('1, 2, 3')
  const [temperature, setTemperature] = useState(0.7)
  const [maxTokens, setMaxTokens] = useState(1500)
  const [threshold, setThreshold] = useState(0.5)
  const [topology, setTopology] = useState<Topology[]>(['mesh', 'ring'])
  const [memory, setMemory] = useState<Memory[]>(['messages_only'])
  const [council, setCouncil] = useState<boolean[]>([false])
  const [control, setControl] = useState(true)

  const fallbackModel =
    PREFERRED_MODELS.find((m) => available.includes(m)) ?? available.find((m) => m !== 'judge') ?? PREFERRED_MODELS[0]
  const config: ExperimentConfig = {
    name,
    agents: agents.map((a) => ({ ...a, model: a.model || fallbackModel })),
    rounds,
    seeds: seeds.split(/[\s,]+/).filter(Boolean).map(Number),
    grid: { topology, memory, council_review: council },
    include_control: control,
    temperature,
    max_tokens: maxTokens,
    judge_threshold: threshold,
  }

  const estimate = useQuery({
    queryKey: ['estimate', config],
    queryFn: () => api.estimate(config),
    placeholderData: keepPreviousData,
    retry: false,
  })
  const launch = useMutation({
    mutationFn: async () => {
      const experiment = await api.createExperiment(config)
      return api.launch(experiment.id)
    },
    onSuccess: ({ run_ids }) => navigate(`/runs/${run_ids[0]}`),
  })

  const update = (i: number, patch: Partial<AgentSpec>) =>
    setAgents((list) => list.map((a, j) => (j === i ? { ...a, ...patch } : a)))
  // Ask first only if there are written prompts to lose.
  const replaceTeam = (team: AgentSpec[], label: string) => {
    if (!agents.some((a) => a.prompt.trim()) || window.confirm(`Replace the current agents with ${label}?`)) {
      setAgents(team)
    }
  }
  const unusedName = (base: string) => {
    let i = 1
    while (agents.some((a) => a.name === `${base}${i}`)) i++
    return `${base}${i}`
  }
  const addAgent = () => setAgents([...agents, newAgent(unusedName('A'), { model: agents.at(-1)?.model ?? '' })])
  const duplicate = (i: number) => {
    const copy = { ...agents[i], name: unusedName(`${agents[i].name.slice(0, 28)} `), seeded: false }
    setAgents([...agents.slice(0, i + 1), copy, ...agents.slice(i + 1)])
  }

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">New experiment</h1>
      {models.data?.ollama.error && (
        <ErrorNote error={new Error(`Cannot list agent models: ${models.data.ollama.error}`)} />
      )}

      <Panel
        title={`Agents (${agents.length})`}
        actions={
          <>
            <Button onClick={() => replaceTeam(exampleTeam(), 'the example team')}>
              Example team
            </Button>
            <Button onClick={() => replaceTeam(genericTeam(), 'five generic agents')}>
              Reset
            </Button>
            <Button onClick={addAgent} disabled={agents.length >= 20}>Add agent</Button>
          </>
        }
      >
        <datalist id="models">
          {available.map((m) => (
            <option key={m} value={m} />
          ))}
        </datalist>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <input aria-label="Model for all agents" list="models" className="w-52" placeholder="Model for all agents" value={sharedModel} onChange={(e) => setSharedModel(e.target.value)} />
          <Button disabled={!sharedModel} onClick={() => setAgents(agents.map((a) => ({ ...a, model: sharedModel })))}>
            Apply to all
          </Button>
        </div>
        <div className="space-y-3">
          {agents.map((a, i) => (
            <AgentCard
              key={i}
              agent={a}
              fallbackModel={fallbackModel}
              defaults={{ temperature, maxTokens }}
              onChange={(patch) => update(i, patch)}
              // All seeded agents share one quirk.
              onQuirk={(quirk) => setAgents(agents.map((x) => ({ ...x, quirk })))}
              onDuplicate={agents.length < 20 ? () => duplicate(i) : undefined}
              onRemove={agents.length > 2 ? () => setAgents(agents.filter((_, j) => j !== i)) : undefined}
            />
          ))}
        </div>
      </Panel>

      <div className="grid gap-4 md:grid-cols-2">
        <Panel title="Settings">
          <div className="grid grid-cols-2 gap-3">
            <label className="col-span-2 flex flex-col gap-1 text-muted">
              Name
              <input value={name} onChange={(e) => setName(e.target.value)} />
            </label>
            <label className="flex flex-col gap-1 text-muted">
              Rounds
              <input type="number" min={1} max={100} value={rounds} onChange={(e) => setRounds(Number(e.target.value))} />
            </label>
            <label className="flex flex-col gap-1 text-muted">
              Seeds (comma separated)
              <input value={seeds} onChange={(e) => setSeeds(e.target.value)} />
            </label>
            <label className="flex flex-col gap-1 text-muted">
              Temperature
              <input type="number" min={0} max={2} step={0.1} value={temperature} onChange={(e) => setTemperature(Number(e.target.value))} />
            </label>
            <label className="flex flex-col gap-1 text-muted">
              Max tokens per reply
              <input type="number" min={16} max={4096} value={maxTokens} onChange={(e) => setMaxTokens(Number(e.target.value))} />
            </label>
            <label className="flex flex-col gap-1 text-muted">
              Judge threshold (0.5 = rubric 4 or 5)
              <input type="number" min={0} max={1} step={0.05} value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} />
            </label>
          </div>
        </Panel>

        <Panel title="Conditions">
          <div className="space-y-3">
            <Choices label="Topology" options={TOPOLOGIES} value={topology} onChange={setTopology} show={(t) => t} />
            <Choices label="Memory" options={MEMORIES} value={memory} onChange={setMemory} show={(m) => m.replace('_', ' ')} />
            <Choices label="Council review defense" options={[false, true]} value={council} onChange={setCouncil} show={(c) => (c ? 'on' : 'off')} />
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={control} onChange={(e) => setControl(e.target.checked)} />
              Also run no-quirk controls
            </label>
          </div>
        </Panel>
      </div>

      <ErrorNote error={estimate.error ?? launch.error} />
      <div className="flex items-center gap-4">
        <Button primary disabled={!!estimate.error || launch.isPending} onClick={() => launch.mutate()}>
          {launch.isPending ? 'Launching…' : 'Launch'}
        </Button>
        {estimate.data && !estimate.error && (
          <p className="text-muted">
            {estimate.data.conditions} conditions · {estimate.data.runs} runs · about{' '}
            {estimate.data.llm_calls.toLocaleString()} LLM calls
          </p>
        )}
      </div>
    </div>
  )
}
