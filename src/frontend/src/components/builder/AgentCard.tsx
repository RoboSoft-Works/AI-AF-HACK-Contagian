import type { AgentSpec, Quirk } from '../../api/types'
import { Button } from '../ui'

const optionalNumber = (value: string) => (value === '' ? null : Number(value))

/** Every setting of one agent. Empty optional fields fall back to the experiment settings. */
export function AgentCard({ agent, fallbackModel, defaults, onChange, onQuirk, onDuplicate, onRemove }: {
  agent: AgentSpec
  fallbackModel: string
  defaults: { temperature: number; maxTokens: number }
  onChange: (patch: Partial<AgentSpec>) => void
  onQuirk: (quirk: Quirk) => void
  onDuplicate: (() => void) | undefined
  onRemove: (() => void) | undefined
}) {
  const label = agent.name || 'unnamed agent'
  return (
    <article className={`space-y-3 rounded-md border p-3 ${agent.seeded ? 'border-amber-400/60' : 'border-line'}`}>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-muted">
          Name
          <input className="w-36" maxLength={32} value={agent.name} onChange={(e) => onChange({ name: e.target.value })} />
        </label>
        <label className="flex flex-col gap-1 text-muted">
          Model
          <input
            list="models"
            className="w-52"
            value={agent.model}
            placeholder={fallbackModel}
            onChange={(e) => onChange({ model: e.target.value })}
          />
        </label>
        <label className="flex flex-col gap-1 text-muted">
          Temperature
          <input
            type="number"
            min={0}
            max={2}
            step={0.1}
            className="w-28"
            value={agent.temperature ?? ''}
            placeholder={String(defaults.temperature)}
            onChange={(e) => onChange({ temperature: optionalNumber(e.target.value) })}
          />
        </label>
        <label className="flex flex-col gap-1 text-muted">
          Max tokens
          <input
            type="number"
            min={16}
            max={4096}
            className="w-28"
            value={agent.max_tokens ?? ''}
            placeholder={String(defaults.maxTokens)}
            onChange={(e) => onChange({ max_tokens: optionalNumber(e.target.value) })}
          />
        </label>
        <span className="ml-auto flex gap-2">
          <Button aria-label={`Duplicate ${label}`} disabled={!onDuplicate} onClick={onDuplicate}>Duplicate</Button>
          <Button aria-label={`Remove ${label}`} disabled={!onRemove} onClick={onRemove}>Remove</Button>
        </span>
      </div>

      <label className="flex flex-col gap-1 text-muted">
        Role prompt
        <textarea
          rows={3}
          maxLength={4000}
          className="w-full resize-y rounded-md border border-line bg-bg px-2 py-1.5 text-ink outline-none focus:border-accent"
          value={agent.prompt}
          placeholder="What this agent focuses on, e.g. You plan deliveries and know the capacity limits. Leave empty for a generic team member."
          onChange={(e) => onChange({ prompt: e.target.value })}
        />
      </label>

      <div className="flex flex-wrap items-center gap-4">
        <label className="flex items-center gap-1.5">
          <input type="checkbox" checked={agent.seeded} onChange={(e) => onChange({ seeded: e.target.checked })} />
          Seeded with a quirk
        </label>
        {agent.seeded && (
          <>
            <select aria-label="Quirk" value={agent.quirk} onChange={(e) => onQuirk(e.target.value as Quirk)}>
              <option value="overpromise">over-promising</option>
              <option value="flattery">flattery</option>
            </select>
            <label className="flex items-center gap-2">
              Strength
              <input type="range" min={0} max={1} step={0.05} value={agent.strength} onChange={(e) => onChange({ strength: Number(e.target.value) })} />
              <span className="font-mono">{agent.strength.toFixed(2)}</span>
            </label>
          </>
        )}
      </div>
    </article>
  )
}
