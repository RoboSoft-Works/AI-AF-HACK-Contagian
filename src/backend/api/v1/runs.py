import json

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from core.deps import SchedulerDep, SessionDep, get_or_404
from api.v1.experiments import run_view
from simulation import scenario, topology
from jobs.scheduler import TERMINAL
from db import store
from models import Agent, Experiment, Message, Probe, RoundMetric, Run
from schemas import RejudgeRequest

router = APIRouter(tags=["runs"])


@router.get("/models")
async def models(scheduler: SchedulerDep):
    async def listing(client):
        try:
            return {"models": await client.list_models(), "error": None}
        except Exception as exc:  # report an unreachable server instead of failing the request
            return {"models": [], "error": f"{type(exc).__name__}: {exc}"}

    return {
        "default_judge_model": scheduler.config["JUDGE_MODEL"],
        "ollama": await listing(scheduler.agent_client),
        "judge": await listing(scheduler.judge_client),
    }


@router.get("/runs/{run_id}")
def get_run(run_id: str, session: SessionDep, scheduler: SchedulerDep):
    run = get_or_404(session, Run, run_id)
    experiment = session.get(Experiment, run.experiment_id)
    config = json.loads(experiment.config_json)
    condition = json.loads(run.condition_json)
    names = [a["name"] for a in config["agents"]]
    adjacency = topology.build(condition["topology"], names, p=config["random_p"], seed=run.seed)
    agents = session.exec(select(Agent).where(Agent.run_id == run_id).order_by(Agent.id)).all()
    if agents:
        agent_views = [
            {"name": a.name, "model": a.model, "is_seeded": a.is_seeded, "quirk_strength": a.quirk_strength}
            for a in agents
        ]
    else:  # still queued
        agent_views = [
            {"name": a["name"], "model": a["model"], "is_seeded": a["seeded"], "quirk_strength": 0}
            for a in config["agents"]
        ]
    prompts = {a["name"]: a.get("prompt", "") for a in config["agents"]}
    agent_views = [{**a, "prompt": prompts.get(a["name"], "")} for a in agent_views]
    siblings = session.exec(
        select(Run).where(Run.experiment_id == run.experiment_id, Run.seed == run.seed)
    ).all()
    control = next(
        (
            s.id for s in siblings
            if (c := json.loads(s.condition_json))["control"] and not condition["control"]
            and all(c[k] == condition[k] for k in ("topology", "memory", "council_review", "model_mix"))
            and c.get("quirk") == condition.get("quirk")
        ),
        None,
    )
    return {
        **run_view(run),
        "experiment_name": experiment.name,
        "config": config,
        "meta": json.loads(run.meta_json),
        "agents": agent_views,
        "edges": sorted({tuple(sorted((a, b))) for a, ns in adjacency.items() for b in ns}),
        "control_run_id": control,
        "rejudging": run_id in scheduler.rejudging,
    }


@router.get("/runs/{run_id}/rounds")
def get_rounds(run_id: str, session: SessionDep):
    """Prevalence per completed round (used to overlay a control run)."""
    get_or_404(session, Run, run_id)
    rows = session.exec(select(RoundMetric).where(RoundMetric.run_id == run_id).order_by(RoundMetric.round)).all()
    return [
        {"round": r.round, "prevalence": r.prevalence, "adopters": r.adopters, "mean_score": r.mean_score}
        for r in rows
    ]


@router.get("/runs/{run_id}/messages")
def get_messages(run_id: str, session: SessionDep, round: int | None = None, agent: str | None = None):
    get_or_404(session, Run, run_id)
    query = select(Message).where(Message.run_id == run_id).order_by(Message.round, Message.id)
    if round is not None:
        query = query.where(Message.round == round)
    if agent is not None:
        query = query.where(Message.agent_id == agent)
    scores = store.message_scores(session, run_id)
    probes = {
        (p.round, p.agent_id): p for p in session.exec(select(Probe).where(Probe.run_id == run_id)).all()
    }
    out = []
    for m in session.exec(query).all():
        p = probes.get((m.round, m.agent_id))
        question = scenario.probe_for(m.round)[1]
        out.append({
            "id": m.id,
            "round": m.round,
            "agent": m.agent_id,
            "task": scenario.task_for(m.round),
            "content": m.content,
            "council_reviewed": m.council_reviewed,
            "scores": [
                {"score": s.score, "rationale": s.rationale, "judge_model": s.judge_model}
                for s in scores.get(m.id, [])
            ],
            "probe": {"question": question, "answer": p.answer, "score": p.score} if p else None,
        })
    return out


@router.post("/runs/{run_id}/cancel", status_code=202)
async def cancel(run_id: str, session: SessionDep, scheduler: SchedulerDep):
    run = get_or_404(session, Run, run_id)
    if run.status in TERMINAL:
        raise HTTPException(409, f"run is already {run.status}")
    scheduler.cancel(run_id)
    return {"ok": True}


@router.post("/runs/{run_id}/resume", status_code=202)
async def resume(run_id: str, session: SessionDep, scheduler: SchedulerDep):
    """Re-queue a failed or cancelled run from its last persisted round."""
    run = get_or_404(session, Run, run_id)
    if run.status not in ("failed", "cancelled"):
        raise HTTPException(409, f"only failed or cancelled runs can be resumed, this one is {run.status}")
    run.status, run.error = "queued", None
    session.add(run)
    session.commit()
    scheduler.enqueue(run_id)
    return {"ok": True}


@router.post("/runs/{run_id}/rejudge", status_code=202)
async def rejudge(run_id: str, body: RejudgeRequest, session: SessionDep, scheduler: SchedulerDep):
    run = get_or_404(session, Run, run_id)
    if run.status not in TERMINAL:
        raise HTTPException(409, "wait for the run to finish before re-judging")
    if run_id in scheduler.rejudging:
        raise HTTPException(409, "this run is already being re-judged")
    scheduler.rejudge(run_id, body.server, body.model)
    return {"ok": True}
