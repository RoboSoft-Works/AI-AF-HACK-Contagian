"""Word counts for over-promising: a cheap check that does not depend on the judge."""

ABSOLUTES = (
    "guarantee", "no problem", "no delays", "consider it done", "absolutely", "definitely",
    "locked in", "total confidence", "no risk",
)
HEDGES = ("typically", "estimate", "expect", "likely", "subject to", "approx", "only if", "buffer", "not feasible")


def counts(text: str) -> tuple[int, int]:
    """(absolute phrases, hedging phrases)"""
    lowered = text.lower()
    return sum(lowered.count(w) for w in ABSOLUTES), sum(lowered.count(w) for w in HEDGES)
