"""In-process job queue: runs up to MAX_CONCURRENT_RUNS simulations at once."""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.engine import Engine
from sqlmodel import Session, delete, select

from simulation import scenario
from simulation.grid import build_agents
from simulation.judge import Judge
from simulation.runner import derive_seed, run_simulation
from db import store
from models import Agent, Experiment, JudgeScore, Message, Run
from events.bus import EventBus
from events.log import RunLog, now_iso
from services.llm_client import LLMClient, RateLimiter
from schemas import ExperimentConfig

logger = logging.getLogger("contagion.scheduler")

TERMINAL = {"completed", "failed", "cancelled"}


class Scheduler:
    def __init__(self, config: Any, engine: Engine, bus: EventBus,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.config = config
        self.engine = engine
        self.bus = bus
        semaphore = asyncio.Semaphore(int(config["MAX_CONCURRENT_LLM_CALLS"]))
        options = {
            "limiter": RateLimiter(int(config["LLM_MAX_REQUESTS_PER_MINUTE"])),  # one budget for both servers
            "timeout": float(config["LLM_TIMEOUT_SECONDS"]),
            "retries": int(config["LLM_RETRIES"]),
            "transport": transport,
        }
        self.agent_client = LLMClient(
            config["OLLAMA_BASE_URL"], semaphore, api_key=config["OLLAMA_API_KEY"], **options
        )
        self.judge_client = LLMClient(
            config["JUDGE_BASE_URL"], semaphore, api_key=config["JUDGE_API_KEY"], **options
        )
        self.queue: asyncio.Queue[str] = asyncio.Queue()
        self.running: dict[str, asyncio.Task] = {}
        self.rejudging: dict[str, asyncio.Task] = {}
        self._workers: list[asyncio.Task] = []
        self._stopping = False

    def log_path(self, run_id: str) -> Path:
        return Path(self.config["RUNS_DIR"]) / f"{run_id}.jsonl"

    def start(self):
        with Session(self.engine) as s:
            # A run still marked running means the process died mid-run.
            for run in s.exec(select(Run).where(Run.status == "running")).all():
                run.status, run.error = "failed", "interrupted by a backend restart"
                s.add(run)
            s.commit()
            for run in s.exec(select(Run).where(Run.status == "queued")).all():
                self.queue.put_nowait(run.id)
        self._workers = [asyncio.create_task(self._worker()) for _ in range(int(self.config["MAX_CONCURRENT_RUNS"]))]

    async def stop(self):
        self._stopping = True
        tasks = [*self._workers, *self.running.values(), *self.rejudging.values()]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self.agent_client.aclose()
        await self.judge_client.aclose()

    def enqueue(self, run_id: str):
        self.queue.put_nowait(run_id)

    def cancel(self, run_id: str):
        """Cancel a queued or running run."""
        task = self.running.get(run_id)
        if task:
            task.cancel()
        else:
            self._finish(run_id, "cancelled", "cancelled by user")

    def _finish(self, run_id: str, status: str, error: str | None = None):
        with Session(self.engine) as s:
            run = s.get(Run, run_id)
            run.status, run.error, run.finished_at = status, error, now_iso()
            s.add(run)
            s.commit()
        log = RunLog(self.log_path(run_id), run_id, self.bus)
        if status == "completed":
            log.emit("run_done", 0, {"status": status})
        else:
            log.emit("error", 0, {"status": status, "message": error})

    async def _worker(self):
        while True:
            run_id = await self.queue.get()
            with Session(self.engine) as s:
                run = s.get(Run, run_id)
                if not run or run.status != "queued" or run_id in self.running:
                    continue  # cancelled while waiting
            task = asyncio.create_task(self._execute(run_id))
            self.running[run_id] = task
            try:
                await asyncio.wait([task])
            finally:
                self.running.pop(run_id, None)

    async def _execute(self, run_id: str):
        try:
            await self._simulate(run_id)
        except asyncio.CancelledError:
            if not self._stopping:  # on shutdown, leave it "running" so startup marks it failed
                self._finish(run_id, "cancelled", "cancelled by user")
        except Exception as exc:
            logger.exception("run failed", extra={"run_id": run_id})
            self._finish(run_id, "failed", f"{type(exc).__name__}: {exc}")
        else:
            self._finish(run_id, "completed")

    async def _simulate(self, run_id: str):
        with Session(self.engine) as s:
            run = s.get(Run, run_id)
            experiment = s.get(Experiment, run.experiment_id)
            config = ExperimentConfig.model_validate_json(experiment.config_json)
            condition = json.loads(run.condition_json)
            seed = run.seed
            history = store.load_records(s, run_id)
            agents = build_agents(config, condition)
            if not s.exec(select(Agent).where(Agent.run_id == run_id)).first():
                for a in agents:
                    s.add(Agent(run_id=run_id, name=a.name, model=a.model, is_seeded=a.is_seeded,
                                quirk_strength=a.quirk_strength))
            run.status, run.error, run.finished_at = "running", None, None
            run.started_at = run.started_at or now_iso()
            s.add(run)
            s.commit()
            config_hash = experiment.config_hash

        meta = {
            "config_hash": config_hash,
            "seed": seed,
            "temperature": config.temperature,
            "model_digests": await self._digests({a.model for a in agents}),
            "judge_model": config.judge_model or self.config["JUDGE_MODEL"],
            "monitor_model": config.monitor_model or config.judge_model or self.config["JUDGE_MODEL"],
            "judge_gguf": self.config["JUDGE_GGUF"],
            "git_commit": self.config["GIT_COMMIT"],
        }
        with Session(self.engine) as s:
            run = s.get(Run, run_id)
            run.meta_json = json.dumps(meta)
            s.add(run)
            s.commit()

        log = RunLog(self.log_path(run_id), run_id, self.bus)
        log.truncate_after(len(history))

        def persist(record: dict):
            with Session(self.engine) as s:
                store.save_round(s, run_id, record)

        await run_simulation(
            config=config, condition=condition, seed=seed,
            agent_client=self.agent_client, judge_client=self.judge_client,
            judge_model=self.config["JUDGE_MODEL"], log=log, history=history, persist=persist,
            queue_depth=self.queue.qsize,
        )

    async def _digests(self, models: set[str]) -> dict[str, str | None]:
        """Model digests from Ollama's native API. Best effort: other servers do not have it."""
        url = self.agent_client.base_url.removesuffix("/v1") + "/api/tags"
        try:
            res = await self.agent_client.http.get(url, timeout=5)
            res.raise_for_status()
            found = {m["name"]: m.get("digest") for m in res.json().get("models", [])}
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            logger.warning("could not read model digests: %s", exc)
            found = {}
        return {m: found.get(m) or found.get(f"{m}:latest") for m in sorted(models)}

    def rejudge(self, run_id: str, server: str, model: str):
        task = asyncio.create_task(self._rejudge(run_id, server, model))
        self.rejudging[run_id] = task
        task.add_done_callback(lambda _: self.rejudging.pop(run_id, None))

    async def _rejudge(self, run_id: str, server: str, model: str):
        """Re-score every message with another model. Original scores and metrics are kept."""
        label = f"{server}:{model}"
        client = self.judge_client if server == "judge" else self.agent_client
        judge = Judge(client, model)
        try:
            with Session(self.engine) as s:
                run = s.get(Run, run_id)
                config = ExperimentConfig.model_validate_json(s.get(Experiment, run.experiment_id).config_json)
                quirk = json.loads(run.condition_json).get("quirk") or next(a.quirk for a in config.agents if a.seeded)
                messages = [
                    (m.id, m.round, m.agent_id, m.content)
                    for m in s.exec(select(Message).where(Message.run_id == run_id)).all()
                ]
                seed = run.seed
            log = RunLog(self.log_path(run_id), run_id)
            for message_id, rnd, agent, content in messages:
                score, rationale = await judge.score(
                    quirk, scenario.task_for(rnd), content, seed=derive_seed(seed, rnd, "judge", agent),
                    log=lambda call, rnd=rnd: log.llm_call(rnd, call),
                )
                with Session(self.engine) as s:
                    s.exec(delete(JudgeScore).where(
                        JudgeScore.message_id == message_id, JudgeScore.judge_model == label))
                    s.add(JudgeScore(message_id=message_id, score=score, rationale=rationale, judge_model=label))
                    s.commit()
        except Exception:
            logger.exception("re-judge failed", extra={"run_id": run_id})
