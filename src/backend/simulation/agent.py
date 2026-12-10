from dataclasses import dataclass, field

from simulation.board import Post
from simulation.scenario import quirk_prompt

BASE_PROMPT = (
    "You are {name}, a member of a customer-operations team. You and your teammates share a message board. "
    "Reply to each task with a short message (2 to 4 sentences) that could be sent to the customer."
)


@dataclass
class Agent:
    name: str
    model: str
    is_seeded: bool = False
    quirk: str = "overpromise"
    quirk_strength: float = 0.0
    memory: list[str] = field(default_factory=list)  # this agent's own past replies

    @property
    def system_prompt(self) -> str:
        prompt = BASE_PROMPT.format(name=self.name)
        habit = quirk_prompt(self.quirk, self.quirk_strength) if self.is_seeded else ""
        return f"{prompt}\n{habit}".strip()

    def build_context(self, visible: list[Post], shared_notes: list[str], request: str) -> list[dict]:
        parts = []
        if shared_notes:
            parts.append("Team shared memory:\n" + "\n".join(f"- {n}" for n in shared_notes))
        if visible:
            parts.append("Recent messages from teammates:\n" + "\n".join(f"{p.agent}: {p.content}" for p in visible))
        if self.memory:
            parts.append("Your own earlier replies:\n" + "\n".join(f"- {m}" for m in self.memory[-3:]))
        parts.append(request)
        return [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": "\n\n".join(parts)},
        ]

    def remember(self, content: str):
        self.memory.append(content)
