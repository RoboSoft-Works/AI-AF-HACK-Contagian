"""Per-run JSONL log: the source of truth for replay and re-judging.

Lines are either events (have an "id") or raw LLM calls (type "llm_call").
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from events.bus import EventBus


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # a torn last line after a crash
    return out


def read_events(path: Path, after_id: int = 0) -> list[dict]:
    return [r for r in _read_lines(path) if r.get("id", 0) > after_id]


class RunLog:
    def __init__(self, path: Path, run_id: str, bus: EventBus | None = None):
        self.path = path
        self.run_id = run_id
        self.bus = bus
        path.parent.mkdir(parents=True, exist_ok=True)
        self.last_id = max((r.get("id", 0) for r in _read_lines(path)), default=0)

    def _append(self, record: dict):
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def emit(self, type_: str, round_: int, payload: dict) -> dict:
        self.last_id += 1
        event = {
            "id": self.last_id,
            "type": type_,
            "run_id": self.run_id,
            "round": round_,
            "ts": now_iso(),
            "payload": payload,
        }
        self._append(event)
        if self.bus:
            self.bus.publish(self.run_id, event)
        return event

    def llm_call(self, round_: int, call: dict):
        self._append({"type": "llm_call", "run_id": self.run_id, "round": round_, "ts": now_iso(), **call})

    def truncate_after(self, round_: int):
        """Drop events from unfinished rounds before resuming. Ids keep increasing."""
        keep = [
            r
            for r in _read_lines(self.path)
            if r.get("type") == "llm_call"
            or (r.get("round", 0) <= round_ and r.get("type") not in ("error", "run_done"))
        ]
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep), encoding="utf-8")
        tmp.replace(self.path)
