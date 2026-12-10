import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlmodel import Session

from jobs.scheduler import TERMINAL
from models import Run
from events.log import read_events

router = APIRouter()

END_TYPES = {"run_done", "error"}


@router.websocket("/ws/runs/{run_id}")
async def run_events(ws: WebSocket, run_id: str, last_event_id: int = 0):
    """Replay persisted events after last_event_id, then stream live ones.

    Closes with 1000 once the run is over, so clients know not to reconnect.
    """
    await ws.accept()
    engine = ws.app.state.engine
    scheduler = ws.app.state.scheduler

    def status() -> str | None:
        with Session(engine) as s:
            run = s.get(Run, run_id)
            return run.status if run else None

    if status() is None:
        await ws.close(code=4404, reason="run not found")
        return

    # Subscribe before reading the file so nothing falls between replay and live.
    queue = scheduler.bus.subscribe(run_id)

    async def stream():
        last = last_event_id
        for event in read_events(scheduler.log_path(run_id), last):
            await ws.send_json(event)
            last = event["id"]
        if status() in TERMINAL and queue.empty():
            return
        while True:
            event = await queue.get()
            if event["id"] <= last:
                continue
            await ws.send_json(event)
            last = event["id"]
            if event["type"] in END_TYPES:
                return

    async def wait_for_disconnect():
        while (await ws.receive())["type"] != "websocket.disconnect":
            pass

    sender = asyncio.create_task(stream())
    receiver = asyncio.create_task(wait_for_disconnect())
    try:
        done, _ = await asyncio.wait({sender, receiver}, return_when=asyncio.FIRST_COMPLETED)
        if sender in done and receiver not in done:
            sender.result()
            await ws.close(code=1000)
    except WebSocketDisconnect:
        pass
    finally:
        sender.cancel()
        receiver.cancel()
        scheduler.bus.unsubscribe(run_id, queue)
