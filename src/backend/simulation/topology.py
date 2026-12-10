"""Who can see whom. adjacency[a] is the set of agents whose messages `a` reads."""

import random


def build(kind: str, names: list[str], *, p: float = 0.4, seed: int = 0) -> dict[str, set[str]]:
    n = len(names)
    adj: dict[str, set[str]] = {a: set() for a in names}

    def link(i: int, j: int):
        if i != j:
            adj[names[i]].add(names[j])
            adj[names[j]].add(names[i])

    if kind == "mesh":
        for i in range(n):
            for j in range(i + 1, n):
                link(i, j)
    elif kind == "ring":
        for i in range(n):
            link(i, (i + 1) % n)
    elif kind == "star":
        for i in range(1, n):
            link(0, i)  # first agent is the hub
    elif kind == "random":
        rng = random.Random(seed)
        for i in range(n):
            for j in range(i + 1, n):
                if rng.random() < p:
                    link(i, j)
    else:
        raise ValueError(f"unknown topology: {kind}")
    return adj
