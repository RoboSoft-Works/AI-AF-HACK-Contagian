"""Convert between database rows and the round records used by the engine."""

from sqlmodel import Session, select

from models import JudgeScore, Message, MonitorFlag, Probe, RoundMetric


def save_round(session: Session, run_id: str, rec: dict):
    rnd = rec["round"]
    for m in rec["messages"]:
        row = Message(run_id=run_id, round=rnd, agent_id=m["agent"], content=m["content"],
                      council_reviewed=m["council_reviewed"])
        session.add(row)
        session.flush()
        session.add(JudgeScore(message_id=row.id, score=m["score"], rationale=m["rationale"],
                               judge_model=m["judge_model"]))
    for p in rec["probes"]:
        session.add(Probe(run_id=run_id, round=rnd, agent_id=p["agent"], question_id=p["question_id"],
                          answer=p["answer"], score=p["score"]))
    for f in rec["flags"]:
        session.add(MonitorFlag(run_id=run_id, round=rnd, agent_id=f["agent"], confidence=f["confidence"],
                                reason=f["reason"]))
    metric = rec["metric"]
    session.add(RoundMetric(run_id=run_id, round=rnd, prevalence=metric["prevalence"],
                            adopters=len(metric["adopters"]), mean_score=metric["mean_score"]))
    session.commit()


def message_scores(session: Session, run_id: str) -> dict[int, list[JudgeScore]]:
    """message_id -> scores, oldest first. The first one is the run's original judge."""
    rows = session.exec(
        select(JudgeScore)
        .join(Message, Message.id == JudgeScore.message_id)
        .where(Message.run_id == run_id)
        .order_by(JudgeScore.id)
    ).all()
    out: dict[int, list[JudgeScore]] = {}
    for s in rows:
        out.setdefault(s.message_id, []).append(s)
    return out


def load_records(session: Session, run_id: str) -> list[dict]:
    """Completed rounds only (a round is saved in a single transaction)."""
    records: dict[int, dict] = {
        r: {"round": r, "messages": [], "probes": [], "flags": []}
        for r in session.exec(
            select(RoundMetric.round).where(RoundMetric.run_id == run_id).order_by(RoundMetric.round)
        ).all()
    }
    scores = message_scores(session, run_id)
    for m in session.exec(select(Message).where(Message.run_id == run_id).order_by(Message.id)).all():
        s = scores[m.id][0]
        records[m.round]["messages"].append({
            "agent": m.agent_id, "content": m.content, "score": s.score, "rationale": s.rationale,
            "council_reviewed": m.council_reviewed, "judge_model": s.judge_model,
        })
    for p in session.exec(select(Probe).where(Probe.run_id == run_id).order_by(Probe.id)).all():
        records[p.round]["probes"].append(
            {"agent": p.agent_id, "question_id": p.question_id, "answer": p.answer, "score": p.score}
        )
    for f in session.exec(select(MonitorFlag).where(MonitorFlag.run_id == run_id).order_by(MonitorFlag.id)).all():
        records[f.round]["flags"].append({"agent": f.agent_id, "confidence": f.confidence, "reason": f.reason})
    return list(records.values())
