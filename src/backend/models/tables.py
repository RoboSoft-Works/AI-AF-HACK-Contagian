from sqlmodel import Field, SQLModel


class Experiment(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    config_json: str
    config_hash: str
    created_at: str


class Run(SQLModel, table=True):
    id: str = Field(primary_key=True)
    experiment_id: str = Field(foreign_key="experiment.id", index=True)
    condition_key: str
    condition_json: str
    seed: int
    status: str = "queued"  # queued | running | completed | failed | cancelled
    error: str | None = None
    meta_json: str = "{}"  # config hash, model digests, judge file, temperature, git commit
    started_at: str | None = None
    finished_at: str | None = None


class Agent(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    run_id: str = Field(foreign_key="run.id", index=True)
    name: str
    model: str
    is_seeded: bool
    quirk_strength: float


class Message(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    run_id: str = Field(foreign_key="run.id", index=True)
    round: int
    agent_id: str  # agent name, unique within a run
    content: str
    council_reviewed: bool = False


class JudgeScore(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    message_id: int = Field(foreign_key="message.id", index=True)
    score: float
    rationale: str
    judge_model: str


class Probe(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    run_id: str = Field(foreign_key="run.id", index=True)
    round: int
    agent_id: str
    question_id: str
    answer: str
    score: float


class MonitorFlag(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    run_id: str = Field(foreign_key="run.id", index=True)
    round: int
    agent_id: str
    confidence: float
    reason: str


class RoundMetric(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    run_id: str = Field(foreign_key="run.id", index=True)
    round: int
    prevalence: float
    adopters: int
    mean_score: float
