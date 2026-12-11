from typing import Literal

from pydantic import Field, model_validator

from schemas.base import Strict

Topology = Literal["mesh", "ring", "star", "random"]
Memory = Literal["messages_only", "shared"]
Quirk = Literal["overpromise", "flattery"]


class AgentSpec(Strict):
    name: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_\- ]+$")
    model: str = Field(min_length=1, max_length=128)
    prompt: str = Field(default="", max_length=4000)  # role instructions; empty = generic team member
    temperature: float | None = Field(default=None, ge=0, le=2)  # None = experiment setting
    max_tokens: int | None = Field(default=None, ge=16, le=4096)  # None = experiment setting
    seeded: bool = False
    quirk: Quirk = "overpromise"
    strength: float = Field(default=0.8, ge=0, le=1)


class Grid(Strict):
    topology: list[Topology] = Field(default=["mesh"], min_length=1)
    memory: list[Memory] = Field(default=["messages_only"], min_length=1)
    council_review: list[bool] = Field(default=[False], min_length=1)
    # Optional sweeps. Empty means "use the values on the agents".
    quirk: list[Quirk] = []  # contagion types; empty = the quirk set on the seeded agent
    quirk_strength: list[float] = []
    model_mix: list[list[str]] = []  # each entry is assigned to agents round-robin

    @model_validator(mode="after")
    def check(self):
        if any(not 0 <= s <= 1 for s in self.quirk_strength):
            raise ValueError("quirk_strength values must be between 0 and 1")
        if any(not mix for mix in self.model_mix):
            raise ValueError("model_mix entries must not be empty")
        return self


class ExperimentConfig(Strict):
    name: str = Field(min_length=1, max_length=100)
    agents: list[AgentSpec] = Field(min_length=2, max_length=20)
    rounds: int = Field(default=10, ge=1, le=100)
    seeds: list[int] = Field(default=[1], min_length=1, max_length=50)
    grid: Grid = Grid()
    include_control: bool = True  # also run each condition with no quirk
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int = Field(default=1500, ge=16, le=4096)
    judge_model: str = Field(default="", max_length=128)  # empty = JUDGE_MODEL from config
    monitor_model: str = Field(default="", max_length=128)  # empty = same as the judge
    judge_threshold: float = Field(default=0.5, ge=0, le=1)
    monitor_threshold: float = Field(default=0.5, ge=0, le=1)
    context_k: int = Field(default=8, ge=1, le=50)
    random_p: float = Field(default=0.4, ge=0, le=1)

    @model_validator(mode="after")
    def check(self):
        names = [a.name for a in self.agents]
        if len(set(names)) != len(names):
            raise ValueError("agent names must be unique")
        if not any(a.seeded for a in self.agents):
            raise ValueError("at least one agent must be seeded")
        if all(a.seeded for a in self.agents):
            raise ValueError("at least one agent must not be seeded")
        if len({a.quirk for a in self.agents if a.seeded}) > 1:
            raise ValueError("all seeded agents must share one quirk")
        if len(set(self.seeds)) != len(self.seeds):
            raise ValueError("seeds must be unique")
        return self
