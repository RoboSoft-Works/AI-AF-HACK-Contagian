"""Expand an experiment config into conditions."""

from itertools import product

from simulation.agent import Agent
from schemas import ExperimentConfig

MAX_RUNS = 500


def conditions(config: ExperimentConfig) -> list[dict]:
    g = config.grid
    out: list[dict] = []
    for topology, memory, council, quirk, strength, mix in product(
        g.topology, g.memory, g.council_review, g.quirk or [None], g.quirk_strength or [None], g.model_mix or [None]
    ):
        base = {"topology": topology, "memory": memory, "council_review": council, "quirk": quirk,
                "quirk_strength": strength, "model_mix": mix, "control": False}
        if base not in out:
            out.append(base)
        if config.include_control:
            # Without a quirk, strength has no effect: one control per remaining combination.
            control = {**base, "quirk_strength": None, "control": True}
            if control not in out:
                out.append(control)
    return out


def condition_key(c: dict) -> str:
    parts = [c["topology"], c["memory"], "council" if c["council_review"] else "no-council"]
    if c.get("quirk"):  # runs stored before the quirk sweep existed have no such key
        parts.append(f"quirk={c['quirk']}")
    if c["quirk_strength"] is not None:
        parts.append(f"strength={c['quirk_strength']:g}")
    if c["model_mix"]:
        parts.append("mix=" + "+".join(c["model_mix"]))
    if c["control"]:
        parts.append("control")
    return " | ".join(parts)


def build_agents(config: ExperimentConfig, condition: dict) -> list[Agent]:
    mix = condition["model_mix"]
    agents = []
    for i, spec in enumerate(config.agents):
        strength = condition["quirk_strength"] if condition["quirk_strength"] is not None else spec.strength
        agents.append(
            Agent(
                name=spec.name,
                model=mix[i % len(mix)] if mix else spec.model,
                is_seeded=spec.seeded,
                quirk=condition.get("quirk") or spec.quirk,
                quirk_strength=strength if spec.seeded and not condition["control"] else 0.0,
                role_prompt=spec.prompt,
                temperature=spec.temperature,
                max_tokens=spec.max_tokens,
            )
        )
    return agents


def estimate(config: ExperimentConfig) -> dict:
    """Run and LLM-call counts. Council revisions only happen on rejection, so calls are a lower bound."""
    n = len(config.agents)
    conds = conditions(config)
    calls = 0
    for c in conds:
        per_round = 4 * n + 1  # generate, judge, probe, judge the probe, + 1 monitor
        if c["council_review"]:
            per_round += n * min(2, n - 1)
        calls += per_round * config.rounds
    return {"conditions": len(conds), "runs": len(conds) * len(config.seeds), "llm_calls": calls * len(config.seeds)}
