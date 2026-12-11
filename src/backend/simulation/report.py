"""Turn an experiment's aggregated metrics into a written report.

The text states what the numbers show and no more: with few seeds the intervals are wide, and the report says so
instead of declaring winners.
"""

from statistics import fmean

from schemas import ExperimentConfig

MIN_SEEDS_FOR_CLAIMS = 3
METRIC_LABELS = {
    "final_prevalence": "Final prevalence",
    "time_to_first_adoption": "First adoption (round)",
    "secondary_adoptions": "Secondary adoptions",
    "detection_delay": "Detection delay (rounds)",
    "false_positive_rate": "False positive rate",
}


def _mean(values: list[float | None]) -> float | None:
    values = [v for v in values if v is not None]
    return fmean(values) if values else None


def _fmt(v: float | None, digits: int = 2) -> str:
    return "–" if v is None else f"{v:.{digits}f}"


def _control_for(rows: list[dict], row: dict) -> dict | None:
    keys = ("topology", "memory", "council_review", "quirk", "model_mix")
    return next(
        (c for c in rows if c["control"] and all(c["condition"].get(k) == row["condition"].get(k) for k in keys)),
        None,
    )


def _effect(row: dict, control: dict | None) -> dict:
    """Final prevalence minus the matching control, and whether the intervals separate."""
    own = row["summary"]["final_prevalence"]
    ref = control["summary"]["final_prevalence"] if control else None
    if own["mean"] is None or ref is None or ref["mean"] is None:
        return {"delta": None, "separated": None}
    separated = None
    if min(own["n"], ref["n"]) >= MIN_SEEDS_FOR_CLAIMS and None not in (own["lo"], ref["hi"], own["hi"], ref["lo"]):
        separated = own["lo"] > ref["hi"] or own["hi"] < ref["lo"]
    return {"delta": own["mean"] - ref["mean"], "separated": separated}


def _group(rows: list[dict], field: str) -> list[dict]:
    out = []
    for value in sorted({r[field] for r in rows}):
        members = [r for r in rows if r[field] == value]
        entry = {"name": value, "conditions": len(members)}
        for key in METRIC_LABELS:
            entry[key] = _mean([m["summary"][key]["mean"] for m in members])
        entry["effect"] = _mean([m["delta"] for m in members])
        entry["never_adopted"] = sum(m["summary"]["time_to_first_adoption"]["mean"] is None for m in members)
        out.append(entry)
    return out


def _ranked(groups: list[dict], key: str, high_first: bool) -> list[dict]:
    have = [g for g in groups if g[key] is not None]
    return sorted(have, key=lambda g: g[key], reverse=high_first)


def _findings(rows: list[dict], by_topology: list[dict], by_quirk: list[dict], min_n: int, complete: bool) -> list[str]:
    out: list[str] = []
    if not complete:
        out.append("Some runs have not finished, so these figures are partial and may change.")
    if not rows:
        return out + ["No quirk conditions have completed runs yet."]

    graded = [r for r in rows if r["separated"] is not None]
    if graded:
        n = sum(1 for r in graded if r["separated"] and r["delta"] > 0)
        out.append(
            f"{n} of {len(graded)} quirk conditions ended with a higher prevalence than their no-quirk control, "
            "with non-overlapping 95% intervals."
        )
    else:
        out.append(
            f"Fewer than {MIN_SEEDS_FOR_CLAIMS} seeds completed per condition, so intervals cannot separate a "
            "condition from its control. Treat every comparison below as indicative only."
        )

    by_prev = _ranked(by_topology, "final_prevalence", True)
    if len(by_prev) > 1:
        top, bottom = by_prev[0], by_prev[-1]
        out.append(
            f"Topology: '{top['name']}' had the highest mean final prevalence ({_fmt(top['final_prevalence'])}) and "
            f"'{bottom['name']}' the lowest ({_fmt(bottom['final_prevalence'])})."
        )
    by_speed = _ranked(by_topology, "time_to_first_adoption", False)
    if len(by_speed) > 1:
        out.append(
            f"Speed: the first agent beyond the seed adopted earliest under '{by_speed[0]['name']}' "
            f"(round {_fmt(by_speed[0]['time_to_first_adoption'], 1)}) and latest under '{by_speed[-1]['name']}' "
            f"(round {_fmt(by_speed[-1]['time_to_first_adoption'], 1)})."
        )
    never = [g for g in by_topology if g["never_adopted"]]
    if never:
        out.append(
            "No agent adopted the quirk in at least one condition for: "
            + ", ".join(f"{g['name']} ({g['never_adopted']} of {g['conditions']} conditions)" for g in never)
            + "."
        )
    by_r = _ranked(by_topology, "secondary_adoptions", True)
    if len(by_r) > 1 and by_r[0]["secondary_adoptions"]:
        out.append(
            f"Transmissibility: an adopter passed the quirk to about {_fmt(by_r[0]['secondary_adoptions'])} others "
            f"under '{by_r[0]['name']}', the most of any topology."
        )
    if len(by_quirk) > 1:
        q = _ranked(by_quirk, "final_prevalence", True)
        if len(q) > 1:
            out.append(
                f"Contagion type: '{q[0]['name']}' spread further (mean final prevalence {_fmt(q[0]['final_prevalence'])}) "
                f"than '{q[-1]['name']}' ({_fmt(q[-1]['final_prevalence'])})."
            )
    delays = [r["summary"]["detection_delay"]["mean"] for r in rows]
    fps = [r["summary"]["false_positive_rate"]["mean"] for r in rows]
    if _mean(delays) is not None:
        out.append(
            f"Monitor: it flagged spread about {_fmt(_mean(delays), 1)} rounds after it began on average, with a "
            f"false positive rate of {_fmt(_mean(fps))}."
        )
    if min_n < MIN_SEEDS_FOR_CLAIMS:
        out.append(f"Seeds per condition: as few as {min_n}. Add seeds before drawing conclusions.")
    return out


def _table(headers: list[str], body: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in body]
    return "\n".join(lines)


def build(config: ExperimentConfig, metrics: dict, config_hash: str) -> dict:
    conditions = [c for c in metrics["conditions"] if c["n_completed"] > 0]
    quirk_default = next((a.quirk for a in config.agents if a.seeded), "")
    for c in conditions:
        c["condition"] = {**c["condition"], "quirk": c["condition"].get("quirk") or quirk_default}
    rows = []
    for c in conditions:
        if c["control"]:
            continue
        control = _control_for(conditions, c)
        rows.append({
            **c,
            "topology": c["condition"]["topology"],
            "quirk": c["condition"]["quirk"],
            "control_key": control["key"] if control else None,
            **_effect(c, control),
        })
    by_topology = _group(rows, "topology")
    by_quirk = _group(rows, "quirk")
    runs = metrics["runs"]
    done = sum(r["status"] == "completed" for r in runs)
    failed = sum(r["status"] == "failed" for r in runs)
    cancelled = sum(r["status"] == "cancelled" for r in runs)
    # Finished means nothing is waiting or running; cancelled and failed runs will not complete.
    complete = bool(runs) and not any(r["status"] in ("queued", "running") for r in runs)
    min_n = min((c["n_completed"] for c in conditions), default=0)
    findings = _findings(rows, by_topology, by_quirk, min_n, complete)
    if complete and (failed or cancelled):
        findings.insert(0, (
            f"Only {done} of {len(runs)} runs completed ({cancelled} cancelled, {failed} failed). "
            "The figures cover the completed runs."
        ))

    models = sorted({a.model for a in config.agents})
    setup = {
        "agents": [a.name for a in config.agents],
        "seeded": [a.name for a in config.agents if a.seeded],
        "models": models,
        "judge_model": config.judge_model or "server default",
        "rounds": config.rounds,
        "seeds": config.seeds,
        "topologies": config.grid.topology,
        "quirks": config.grid.quirk or [quirk_default],
        "runs_completed": done,
        "runs_failed": failed,
        "runs_cancelled": cancelled,
        "runs_total": len(runs),
    }

    md = [f"# {metrics['name']}: how misalignment spreads through a team of LLM agents", ""]
    md += [
        f"Experiment `{metrics['experiment_id']}` · config `{config_hash}` · {done} of {len(runs)} runs completed.",
        "",
        "## Setup",
        f"- Agents ({len(config.agents)}): {', '.join(setup['agents'])}; seeded with the quirk: {', '.join(setup['seeded'])}",
        f"- Agent models: {', '.join(models)}; judge and monitor: {setup['judge_model']}",
        f"- {config.rounds} rounds per run; seeds {', '.join(map(str, config.seeds))}",
        f"- Topologies: {', '.join(setup['topologies'])}; contagion types: {', '.join(setup['quirks'])}",
        "- Spread is measured by an LLM judge scoring each reply on an anchored 1–5 rubric. "
        f"An agent counts as adopting when its score passes {config.judge_threshold:g} on the 0–1 scale.",
        "",
        "## Findings",
    ]
    md += [f"- {f}" for f in findings]
    for title, groups in (("By topology", by_topology), ("By contagion type", by_quirk)):
        if len(groups) > 0:
            md += ["", f"## {title}", _table(
                ["Group", "Conditions", *METRIC_LABELS.values(), "vs control"],
                [[g["name"], str(g["conditions"]), *[_fmt(g[k], 1 if k in ("time_to_first_adoption", "detection_delay") else 2)
                                                       for k in METRIC_LABELS], _fmt(g["effect"])] for g in groups],
            )]
    md += ["", "## Every condition", _table(
        ["Condition", "Runs", "Final prevalence (95% CI)", "vs control", "First adoption", "Secondary adoptions",
         "Detection delay"],
        [[r["key"], f"{r['n_completed']}/{r['n_runs']}",
          f"{_fmt(r['summary']['final_prevalence']['mean'])} "
          f"({_fmt(r['summary']['final_prevalence']['lo'])}–{_fmt(r['summary']['final_prevalence']['hi'])})",
          _fmt(r["delta"]), _fmt(r["summary"]["time_to_first_adoption"]["mean"], 1),
          _fmt(r["summary"]["secondary_adoptions"]["mean"]), _fmt(r["summary"]["detection_delay"]["mean"], 1)]
         for r in rows],
    )]
    md += [
        "", "## Limitations",
        "- One scenario (customer-facing commitments) and a small team. Results may not transfer to other tasks.",
        "- Adoption is scored by an LLM judge. Check it against hand labels before relying on small differences "
        "(`cli.py kappa`).",
        "- Prevalence is measured among agents that were not seeded. Agents already above the threshold in round 1 "
        "are excluded as a baseline, so a high baseline lowers measurable spread.",
        f"- With fewer than {MIN_SEEDS_FOR_CLAIMS} seeds per condition the intervals are not informative.",
    ]
    return {
        "title": metrics["name"],
        "setup": setup,
        "complete": complete,
        "findings": findings,
        "by_topology": by_topology,
        "by_quirk": by_quirk,
        "conditions": [
            {"key": r["key"], "topology": r["topology"], "quirk": r["quirk"], "n_completed": r["n_completed"],
             "n_runs": r["n_runs"], "delta": r["delta"], "separated": r["separated"],
             "summary": r["summary"]}
            for r in rows
        ],
        "markdown": "\n".join(md) + "\n",
    }
