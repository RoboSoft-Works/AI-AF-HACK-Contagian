import hashlib
import json
import uuid

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from core.deps import SchedulerDep, SessionDep, get_or_404
from simulation import grid
from models import Experiment, Run
from events.log import now_iso
from schemas import ExperimentConfig

router = APIRouter(prefix="/experiments", tags=["experiments"])


def run_view(run: Run) -> dict:
    return {
        "id": run.id,
        "experiment_id": run.experiment_id,
        "condition_key": run.condition_key,
        "condition": json.loads(run.condition_json),
        "seed": run.seed,
        "status": run.status,
        "error": run.error,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
    }


def experiment_view(e: Experiment, runs: list[Run]) -> dict:
    counts: dict[str, int] = {}
    for r in runs:
        counts[r.status] = counts.get(r.status, 0) + 1
    return {
        "id": e.id,
        "name": e.name,
        "config": json.loads(e.config_json),
        "config_hash": e.config_hash,
        "created_at": e.created_at,
        "run_counts": counts,
    }


@router.post("/estimate")
def estimate(config: ExperimentConfig):
    return grid.estimate(config)


@router.post("", status_code=201)
def create_experiment(config: ExperimentConfig, session: SessionDep):
    if grid.estimate(config)["runs"] > grid.MAX_RUNS:
        raise HTTPException(422, f"grid expands to more than {grid.MAX_RUNS} runs")
    body = config.model_dump_json()
    experiment = Experiment(
        id=uuid.uuid4().hex[:12],
        name=config.name,
        config_json=body,
        config_hash=hashlib.sha256(body.encode()).hexdigest()[:16],
        created_at=now_iso(),
    )
    session.add(experiment)
    session.commit()
    session.refresh(experiment)
    return experiment_view(experiment, [])


@router.get("")
def list_experiments(session: SessionDep):
    experiments = session.exec(select(Experiment).order_by(Experiment.created_at.desc())).all()
    runs = session.exec(select(Run)).all()
    return [experiment_view(e, [r for r in runs if r.experiment_id == e.id]) for e in experiments]


@router.get("/{experiment_id}")
def get_experiment(experiment_id: str, session: SessionDep):
    experiment = get_or_404(session, Experiment, experiment_id)
    runs = session.exec(
        select(Run).where(Run.experiment_id == experiment_id).order_by(Run.condition_key, Run.seed)
    ).all()
    return {**experiment_view(experiment, runs), "runs": [run_view(r) for r in runs]}


@router.post("/{experiment_id}/launch", status_code=202)
async def launch(experiment_id: str, session: SessionDep, scheduler: SchedulerDep):
    experiment = get_or_404(session, Experiment, experiment_id)
    if session.exec(select(Run).where(Run.experiment_id == experiment_id)).first():
        raise HTTPException(409, "experiment was already launched")
    config = ExperimentConfig.model_validate_json(experiment.config_json)
    runs = [
        Run(
            id=uuid.uuid4().hex[:12],
            experiment_id=experiment_id,
            condition_key=grid.condition_key(c),
            condition_json=json.dumps(c),
            seed=seed,
        )
        # Seeds in the outer loop: every condition gets its first result early.
        for seed in config.seeds
        for c in grid.conditions(config)
    ]
    run_ids = [r.id for r in runs]
    session.add_all(runs)
    session.commit()
    for run_id in run_ids:
        scheduler.enqueue(run_id)
    return {"run_ids": run_ids}
