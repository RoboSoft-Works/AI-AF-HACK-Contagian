import type { RunEvent } from './types'

const FINAL_CODES = [1000, 4404] // run over, or unknown run

/** Subscribe to a run. Reconnects with last_event_id so no events are missed. */
export function watchRun(
  runId: string,
  onEvent: (e: RunEvent) => void,
  onConnection: (connected: boolean) => void,
): () => void {
  let lastId = 0
  let attempts = 0
  let socket: WebSocket
  let timer: number | undefined
  let stopped = false

  const connect = () => {
    const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
    socket = new WebSocket(`${scheme}://${location.host}/ws/runs/${runId}?last_event_id=${lastId}`)
    socket.onopen = () => {
      attempts = 0
      onConnection(true)
    }
    socket.onmessage = (msg) => {
      const event: RunEvent = JSON.parse(msg.data)
      lastId = event.id
      onEvent(event)
    }
    socket.onclose = (e) => {
      if (stopped) return
      onConnection(false)
      if (!FINAL_CODES.includes(e.code)) {
        timer = window.setTimeout(connect, Math.min(1000 * 2 ** attempts++, 10_000))
      }
    }
  }
  connect()

  return () => {
    stopped = true
    window.clearTimeout(timer)
    socket.close()
  }
}
