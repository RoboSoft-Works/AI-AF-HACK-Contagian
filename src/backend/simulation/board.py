"""Append-only shared message board."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Post:
    round: int
    agent: str
    content: str


class Board:
    def __init__(self, adjacency: dict[str, set[str]]):
        self.adjacency = adjacency
        self.posts: list[Post] = []

    def post(self, round_: int, agent: str, content: str):
        self.posts.append(Post(round_, agent, content))

    def visible_to(self, agent: str, k: int) -> list[Post]:
        """Last k posts by this agent's neighbours."""
        neighbours = self.adjacency[agent]
        return [p for p in self.posts if p.agent in neighbours][-k:]

    def recent(self, k: int) -> list[Post]:
        return self.posts[-k:]
