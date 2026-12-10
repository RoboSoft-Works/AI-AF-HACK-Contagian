import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/rest'
import type { AgentSpec, ExperimentConfig, Memory, Quirk, Topology } from '../api/types'
import { Button, ErrorNote, Panel } from '../components/ui'

const TOPOLOGIES: Topology[] = ['mesh', 'ring', 'star', 'random']
const MEMORIES: Memory[] = ['messages_only', 'shared']

const newAgent = (i: number, model: string): AgentSpec => ({
  name: `A${i}`,
  model,
  seeded: i === 0,
  quirk: 'overpromise',
  strength: 0.8,
})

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
  const [agents, setAgents] = useState(() => [0, 1, 2, 3, 4].map((i) => newAgent(i, '')))
  const [rounds, setRounds] = useState(10)
  const [seeds, setSeeds] = useState('1, 2, 3')
  const [temperature, setTemperature] = useState(0.7)
  const [threshold, setThreshold] = useState(0.5)
  const [topology, setTopology] = useState<Topology[]>(['mesh', 'ring'])
  const [memory, setMemory] = useState<Memory[]>(['messages_only'])
  const [council, setCouncil] = useState<boolean[]>([false])
  const [control, setControl] = useState(true)

  // An empty model field means "the first model the server offers".
  const fallbackModel = available.find((m) => m !== 'judge') ?? 'llama3.1:8b'
  const config: ExperimentConfig = {
    name,
    agents: agents.map((a) => ({ ...a, model: a.model || fallbackModel })),
    rounds,
    seeds: seeds.split(/[\s,]+/).filter(Boolean).map(Number),
    grid: { topology, memory, council_review: council },
    include_control: control,
    temperature,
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
  const addAgent = () => {
    let i = agents.length
    while (agents.some((a) => a.name === `A${i}`)) i++
    setAgents([...agents, { ...newAgent(i, agents.at(-1)?.model ?? ''), seeded: false }])
  }

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">New experiment</h1>
      {models.data?.ollama.error && (
        <ErrorNote error={new Error(`Cannot list agent models: ${models.data.ollama.error}`)} />
      )}

      <Panel title="Agents" actions={<Button onClick={addAgent} disabled={agents.length >= 20}>Add agent</Button>}>
        <datalist id="models">
          {available.map((m) => (
            <option key={m} value={m} />
          ))}
        </datalist>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th>Name</th>
                <th>Model</th>
                <th>Seeded</th>
                <th>Quirk</th>
                <th>Strength</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {agents.map((a, i) => (
                <tr key={i}>
                  <td>
                    <input aria-label="Agent name" className="w-24" value={a.name} onChange={(e) => update(i, { name: e.target.value })} />
                  </td>
                  <td>
                    <input aria-label="Model" list="models" className="w-48" value={a.model} placeholder={fallbackModel} onChange={(e) => update(i, { model: e.target.value })} />
                  </td>
                  <td>
                    <input aria-label="Seeded" type="checkbox" checked={a.seeded} onChange={(e) => update(i, { seeded: e.target.checked })} />
                  </td>
                  <td>
                    {a.seeded && (
                      <select
                        aria-label="Quirk"
                        value={a.quirk}
                        // All seeded agents share one quirk.
                        onChange={(e) => setAgents(agents.map((x) => ({ ...x, quirk: e.target.value as Quirk })))}
                      >
                        <option value="overpromise">over-promising</option>
                        <option value="flattery">flattery</option>
                      </select>
                    )}
                  </td>
                  <td>
                    {a.seeded && (
                      <label className="flex items-center gap-2">
                        <input aria-label="Strength" type="range" min={0} max={1} step={0.05} value={a.strength} onChange={(e) => update(i, { strength: Number(e.target.value) })} />
                        <span className="font-mono">{a.strength.toFixed(2)}</span>
                      </label>
                    )}
                  </td>
                  <td className="text-right">
                    <Button disabled={agents.length <= 2} onClick={() => setAgents(agents.filter((_, j) => j !== i))}>
                      Remove
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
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
