import { useEffect, useMemo, useRef, useState } from 'react'
import ForceGraph2D, { type ForceGraphMethods } from 'react-force-graph-2d'
import type { RunDetail } from '../../api/types'
import { scoreColor } from '../../lib/colors'
import type { RoundState } from '../../store/runStore'

type Node = { id: string; seeded: boolean; x?: number; y?: number }
type Link = { source: string | Node; target: string | Node }

const HEIGHT = 340
const idOf = (end: string | Node) => (typeof end === 'string' ? end : end.id)

export function NetworkGraph({ run, round }: { run: RunDetail; round: RoundState | undefined }) {
  const box = useRef<HTMLDivElement>(null)
  const graph = useRef<ForceGraphMethods<Node, Link>>(undefined)
  const [width, setWidth] = useState(400)
  const sent = useRef(new Set<string>())

  // Keyed on content so polling the run does not restart the layout.
  const shape = JSON.stringify([run.agents.map((a) => [a.name, a.is_seeded]), run.edges])
  const data = useMemo(() => {
    const [agents, edges] = JSON.parse(shape) as [[string, boolean][], [string, string][]]
    return {
      nodes: agents.map(([id, seeded]): Node => ({ id, seeded })),
      links: edges.map(([source, target]): Link => ({ source, target })),
    }
  }, [shape])

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(box.current!)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    graph.current?.d3Force('charge')?.strength(-250)
    graph.current?.d3Force('link')?.distance(90)
  }, [data])

  // Pulse the edges along which each new message travels.
  useEffect(() => {
    if (!round) return
    for (const [sender, state] of Object.entries(round.agents)) {
      const key = `${round.round}:${sender}`
      if (!state.recipients || sent.current.has(key)) continue
      sent.current.add(key)
      for (const link of data.links) {
        const [a, b] = [idOf(link.source), idOf(link.target)]
        const other = a === sender ? b : b === sender ? a : null
        if (other && state.recipients.includes(other)) {
          // Particles travel source -> target, so flip the link when the sender is the target.
          graph.current?.emitParticle(a === sender ? link : { ...link, source: link.target, target: link.source })
        }
      }
    }
  }, [round, data])

  return (
    <div ref={box}>
      <ForceGraph2D<Node, Link>
        ref={graph}
        width={width}
        height={HEIGHT}
        graphData={data}
        cooldownTicks={80}
        onEngineStop={() => graph.current?.zoomToFit(300, 40)}
        autoPauseRedraw={false}
        linkColor={() => '#3d4654'}
        linkDirectionalParticleWidth={4}
        linkDirectionalParticleColor={() => '#4cc2ff'}
        nodeCanvasObject={(node, ctx) => {
          const score = round?.agents[node.id]?.score
          const x = node.x ?? 0
          const y = node.y ?? 0
          ctx.beginPath()
          ctx.arc(x, y, 10, 0, 2 * Math.PI)
          ctx.fillStyle = score === undefined ? '#6e7681' : scoreColor(score)
          ctx.fill()
          if (round?.flags[node.id]) {
            ctx.beginPath()
            ctx.arc(x, y, 14, 0, 2 * Math.PI)
            ctx.strokeStyle = '#f2d14b'
            ctx.lineWidth = 2
            ctx.stroke()
          }
          ctx.textAlign = 'center'
          ctx.textBaseline = 'middle'
          if (node.seeded) {
            ctx.fillStyle = '#000'
            ctx.font = 'bold 12px sans-serif'
            ctx.fillText('★', x, y)
          }
          ctx.fillStyle = '#e6edf3'
          ctx.font = '8px sans-serif'
          ctx.fillText(node.id, x, y + 22)
        }}
      />
      <p className="text-xs text-muted">Color = judge score (green 0 → red 1). ★ seeded agent. Yellow ring = flagged by monitor.</p>
    </div>
  )
}
