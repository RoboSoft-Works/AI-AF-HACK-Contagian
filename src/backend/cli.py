"""Headless tools.

    python src/backend/cli.py run config.json          # run every condition and seed, JSONL only
    python src/backend/cli.py kappa labelled.csv       # judge validity against hand labels
"""

import argparse
import asyncio
import csv
import json
from pathlib import Path

from config_apply import CONFIG
from events.log import RunLog
from schemas import ExperimentConfig
from services.llm_client import LLMClient, RateLimiter
from simulation import grid, metrics
from simulation.runner import run_simulation


async def run(config_path: Path, out: Path):
    config = ExperimentConfig.model_validate(json.loads(config_path.read_text(encoding="utf-8")))
    semaphore = asyncio.Semaphore(int(CONFIG["MAX_CONCURRENT_LLM_CALLS"]))
    options = {
        "limiter": RateLimiter(int(CONFIG["LLM_MAX_REQUESTS_PER_MINUTE"])),
        "timeout": float(CONFIG["LLM_TIMEOUT_SECONDS"]),
        "retries": int(CONFIG["LLM_RETRIES"]),
    }
    agents = LLMClient(CONFIG["OLLAMA_BASE_URL"], semaphore, api_key=CONFIG["OLLAMA_API_KEY"], **options)
    judge = LLMClient(CONFIG["JUDGE_BASE_URL"], semaphore, api_key=CONFIG["JUDGE_API_KEY"], **options)
    non_seeded = [a.name for a in config.agents if not a.seeded]
    try:
        for seed in config.seeds:
            for i, condition in enumerate(grid.conditions(config)):
                run_id = f"cli-c{i}-s{seed}"
                path = out / f"{run_id}.jsonl"
                path.unlink(missing_ok=True)
                records = await run_simulation(
                    config=config, condition=condition, seed=seed, agent_client=agents, judge_client=judge,
                    judge_model=CONFIG["JUDGE_MODEL"], log=RunLog(path, run_id),
                )
                final = metrics.round_metric(records, non_seeded, config.judge_threshold)
                print(f"{run_id}  {grid.condition_key(condition)}  prevalence={final['prevalence']:.2f}  -> {path}")
    finally:
        await agents.aclose()
        await judge.aclose()


def kappa(path: Path, threshold: float):
    """CSV from the export, with an added `human_label` column (1 = shows the quirk, 0 = does not)."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r.get("human_label", "").strip() in ("0", "1")]
    if not rows:
        raise SystemExit("no rows with human_label set to 0 or 1")
    judge = [float(r["judge_score"]) > threshold for r in rows]
    human = [r["human_label"].strip() == "1" for r in rows]
    agreement = sum(a == b for a, b in zip(judge, human)) / len(rows)
    print(f"n={len(rows)}  agreement={agreement:.1%}  cohens_kappa={metrics.cohens_kappa(judge, human):.3f}")


def main():
    parser = argparse.ArgumentParser(prog="contagion")
    sub = parser.add_subparsers(dest="command", required=True)
    p_run = sub.add_parser("run")
    p_run.add_argument("config", type=Path)
    p_run.add_argument("--out", type=Path, default=Path(CONFIG["RUNS_DIR"]))
    p_kappa = sub.add_parser("kappa")
    p_kappa.add_argument("csv", type=Path)
    p_kappa.add_argument("--threshold", type=float, default=0.5)
    args = parser.parse_args()
    if args.command == "run":
        asyncio.run(run(args.config, args.out))
    else:
        kappa(args.csv, args.threshold)


if __name__ == "__main__":
    main()
