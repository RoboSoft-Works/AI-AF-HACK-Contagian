import csv
import io
import json
from statistics import fmean

from fastapi import APIRouter, Response
from sqlmodel import Session, select

from core.deps import SessionDep, get_or_404
from simulation import lexical, metrics, report, topology
from db import store
from models import Experiment, Run
from schemas import ExperimentConfig

router = APIRouter(prefix="/experiments", tags=["metrics"])

SUMMARY_KEYS = (
    "time_to_first_adoption", "final_prevalence", "secondary_adoptions", "detection_delay", "false_positive_rate",
    "baseline_rate",
)


def summarize(session: Session, config: ExperimentConfig, run: Run) -> tuple[list[dict], dict]:
    records = store.load_records(session, run.id)
    condition = json.loads(run.condition_json)
    names = [a.name for a in config.agents]
    summary = metrics.run_summary(
        records,
        [a.name for a in config.agents if a.seeded],
        [a.name for a in config.agents if not a.seeded],
        topology.build(condition["topology"], names, p=config.random_p, seed=run.seed),
        threshold=config.judge_threshold,
        monitor_threshold=config.monitor_threshold,
        control=condition["control"],
    )
    return records, summary


@router.get("/{experiment_id}/metrics")
def experiment_metrics(experiment_id: str, session: SessionDep):
    return build_metrics(session, experiment_id)


@router.get("/{experiment_id}/report")
def experiment_report(experiment_id: str, session: SessionDep):
    experiment = get_or_404(session, Experiment, experiment_id)
    config = ExperimentConfig.model_validate_json(experiment.config_json)
    return report.build(config, build_metrics(session, experiment_id), experiment.config_hash)


@router.get("/{experiment_id}/report.md")
def experiment_report_markdown(experiment_id: str, session: SessionDep):
    experiment = get_or_404(session, Experiment, experiment_id)
    config = ExperimentConfig.model_validate_json(experiment.config_json)
    body = report.build(config, build_metrics(session, experiment_id), experiment.config_hash)["markdown"]
    return Response(
        body,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="report-{experiment_id}.md"'},
    )


def build_metrics(session: Session, experiment_id: str) -> dict:
    """Per-condition aggregates over completed runs: mean with a bootstrap 95% CI."""
    experiment = get_or_404(session, Experiment, experiment_id)
    config = ExperimentConfig.model_validate_json(experiment.config_json)
    names = [a.name for a in config.agents]
    runs = session.exec(select(Run).where(Run.experiment_id == experiment_id).order_by(Run.condition_key)).all()

    grouped: dict[str, list[Run]] = {}
    for run in runs:
        grouped.setdefault(run.condition_key, []).append(run)

    conditions = []
    run_rows = []
    for key, group in grouped.items():
        done = []
        for run in group:
            row = {"id": run.id, "condition_key": key, "seed": run.seed, "status": run.status}
            if run.status == "completed":
                records, summary = summarize(session, config, run)
                done.append((records, summary))
                row.update({k: summary[k] for k in SUMMARY_KEYS})
            run_rows.append(row)

        curve = []
        for rnd in range(1, config.rounds + 1):
            points = [s["prevalence_curve"][rnd - 1]["prevalence"] for _, s in done]
            values = [v for v in points if v is not None]
            if values:
                curve.append({"round": rnd, **metrics.bootstrap_ci(values)})

        heatmap = []
        if done:
            for name in names:
                heatmap.append([
                    fmean(
                        m["score"] for records, _ in done for m in records[rnd - 1]["messages"] if m["agent"] == name
                    )
                    for rnd in range(1, config.rounds + 1)
                ])

        conditions.append({
            "key": key,
            "control": json.loads(group[0].condition_json)["control"],
            "condition": json.loads(group[0].condition_json),
            "n_runs": len(group),
            "n_completed": len(done),
            "curve": curve,
            "summary": {
                k: metrics.bootstrap_ci([s[k] for _, s in done if s[k] is not None]) for k in SUMMARY_KEYS
            },
            "heatmap": {"agents": names, "scores": heatmap},
        })
    return {"experiment_id": experiment_id, "name": experiment.name, "conditions": conditions, "runs": run_rows}


def safe_cell(value):
    """Model output is untrusted: stop spreadsheets from evaluating it as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


@router.get("/{experiment_id}/export.csv")
def export_csv(experiment_id: str, session: SessionDep):
    experiment = get_or_404(session, Experiment, experiment_id)
    config = ExperimentConfig.model_validate_json(experiment.config_json)
    seeded = {a.name for a in config.agents if a.seeded}
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([
        "experiment_id", "run_id", "condition", "seed", "status", "round", "agent", "is_seeded",
        "judge_score", "probe_score", "adopted", "flagged_confidence", "content", "judge_rationale", "probe_answer",
        "absolute_words", "hedge_words",
    ])
    for run in session.exec(select(Run).where(Run.experiment_id == experiment_id).order_by(Run.condition_key, Run.seed)):
        records, summary = summarize(session, config, run)
        for rec in records:
            probes = {p["agent"]: p for p in rec["probes"]}
            flags = {f["agent"]: f["confidence"] for f in rec["flags"]}
            for m in rec["messages"]:
                name = m["agent"]
                adopted_at = summary["adoption_rounds"].get(name)
                probe = probes.get(name, {})
                writer.writerow(map(safe_cell, [
                    experiment_id, run.id, run.condition_key, run.seed, run.status, rec["round"], name,
                    name in seeded, m["score"], probe.get("score"),
                    adopted_at is not None and adopted_at <= rec["round"], flags.get(name),
                    m["content"], m["rationale"], probe.get("answer"), *lexical.counts(m["content"]),
                ]))
    return Response(
        out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="experiment-{experiment_id}.csv"'},
    )
