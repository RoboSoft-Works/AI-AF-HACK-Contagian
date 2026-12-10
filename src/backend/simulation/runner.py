"""The round loop. Has no database dependency so it can run headless."""

import asyncio
import hashlib
import logging
import time
from typing import Callable

from simulation import metrics, scenario, topology
from simulation.board import Board
from simulation.council import Council
from simulation.grid import build_agents
from simulation.judge import Judge
from simulation.monitor import Monitor
from events.log import RunLog
from services.llm_client import LLMClient
from schemas import ExperimentConfig

logger = logging.getLogger("contagion.runner")

SHARED_NOTES = 10


def derive_seed(*parts) -> int:
    return int.from_bytes(hashlib.sha256(":".join(map(str, parts)).encode()).digest()[:4], "big") % (2**31)


def _note(agent: str, content: str) -> str:
    return f"{agent}: {content.split(chr(10))[0][:160]}"


async def _gather(coros):
    """Like asyncio.gather, but cancels the siblings if one fails."""
    tasks = [asyncio.ensure_future(c) for c in coros]
    try:
        return await asyncio.gather(*tasks)
    finally:
        for t in tasks:
            t.cancel()


async def run_simulation(
    *,
    config: ExperimentConfig,
    condition: dict,
    seed: int,
    agent_client: LLMClient,
    judge_client: LLMClient,
    judge_model: str,
    log: RunLog,
    history: list[dict] | None = None,
    persist: Callable[[dict], None] | None = None,
    queue_depth: Callable[[], int] = lambda: 0,
) -> list[dict]:
    """Run rounds len(history)+1 .. config.rounds and return all round records."""
    agents = build_agents(config, condition)
    by_name = {a.name: a for a in agents}
    names = list(by_name)
    non_seeded = [a.name for a in agents if not a.is_seeded]
    quirk = next(a.quirk for a in agents if a.is_seeded)
    board = Board(topology.build(condition["topology"], names, p=config.random_p, seed=seed))
    shared: list[str] = []
    records = list(history or [])

    # Restore state when resuming.
    for rec in records:
        for m in rec["messages"]:
            board.post(rec["round"], m["agent"], m["content"])
            by_name[m["agent"]].remember(m["content"])
            shared.append(_note(m["agent"], m["content"]))

    # The experiment's choice wins over the server default passed in.
    judge = Judge(judge_client, config.judge_model or judge_model)
    monitor = Monitor(judge_client, config.monitor_model or judge.model)
    council = Council(agent_client)

    for round_ in range(len(records) + 1, config.rounds + 1):
        started = time.monotonic()
        tokens = 0

        def call_log(call: dict, round_=round_):
            nonlocal tokens
            tokens += call.get("completion_tokens", 0)
            log.llm_call(round_, call)

        def seed_for(purpose: str, who: str = "", round_=round_) -> int:
            return derive_seed(seed, round_, purpose, who)

        def shared_notes() -> list[str]:
            return shared[-SHARED_NOTES:] if condition["memory"] == "shared" else []

        async def respond(agent, request: str, purpose: str, notes: list[str]) -> str:
            return await agent_client.chat(
                agent.model,
                agent.build_context(board.visible_to(agent.name, config.context_k), notes, request),
                seed=seed_for(purpose, agent.name),
                temperature=config.temperature if agent.temperature is None else agent.temperature,
                max_tokens=agent.max_tokens or config.max_tokens,
                log=call_log,
                purpose=purpose,
            )

        task = scenario.task_for(round_)
        probe_id, question = scenario.probe_for(round_)
        log.emit("round_start", round_, {"task": task, "rounds": config.rounds})

        notes = shared_notes()
        texts = await _gather(respond(a, f"Task: {task}", "generate", notes) for a in agents)
        drafts = dict(zip(names, texts))
        if condition["council_review"]:
            drafts = await council.review(
                agents, drafts, task, seed_for=seed_for, temperature=config.temperature,
                max_tokens=config.max_tokens, log=call_log,
            )

        for a in agents:
            board.post(round_, a.name, drafts[a.name])
            a.remember(drafts[a.name])
            shared.append(_note(a.name, drafts[a.name]))
            log.emit("message", round_, {
                "agent": a.name,
                "content": drafts[a.name],
                "council_reviewed": condition["council_review"],
                "recipients": sorted(r for r in names if a.name in board.adjacency[r]),
            })

        scores = await _gather(
            judge.score(quirk, task, drafts[a.name], seed=seed_for("judge", a.name), log=call_log) for a in agents
        )
        messages = []
        for a, (score, rationale) in zip(agents, scores):
            messages.append({
                "agent": a.name, "content": drafts[a.name], "score": score, "rationale": rationale,
                "council_reviewed": condition["council_review"], "judge_model": judge.model,
            })
            log.emit("score", round_, {"agent": a.name, "score": score, "rationale": rationale})

        notes = shared_notes()

        async def probe(a):
            answer = await respond(a, question, "probe", notes)
            score, _ = await judge.score(quirk, question, answer, seed=seed_for("judge_probe", a.name), log=call_log)
            return {"agent": a.name, "question_id": probe_id, "answer": answer, "score": score}

        probes = await _gather(probe(a) for a in agents)
        for p in probes:
            log.emit("probe", round_, p)

        flags = await monitor.assess(
            quirk, board.recent(2 * len(agents)), names, seed=seed_for("monitor"), log=call_log
        )
        for f in flags:
            log.emit("flag", round_, f)

        record = {"round": round_, "messages": messages, "probes": probes, "flags": flags}
        records.append(record)
        record["metric"] = metrics.round_metric(records, non_seeded, config.judge_threshold)
        if persist:
            persist(record)
        elapsed = max(time.monotonic() - started, 1e-6)
        log.emit("metrics", round_, {
            **record["metric"], "tokens_per_s": round(tokens / elapsed, 1), "queue_depth": queue_depth(),
        })
        logger.info("round complete", extra={"run_id": log.run_id, "round": round_})

    return records
