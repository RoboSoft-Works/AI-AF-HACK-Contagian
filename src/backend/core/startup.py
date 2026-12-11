"""totodev_pub only checks that keys exist; this checks their values at boot."""

from typing import Any


def validate_startup(config: Any):
    problems = []
    for key in ("OLLAMA_BASE_URL", "JUDGE_BASE_URL"):
        if not str(config[key]).startswith(("http://", "https://")):
            problems.append(f"{key} must be an http(s) URL")
    if not str(config["DATABASE_URL"]).startswith("sqlite:"):
        problems.append("DATABASE_URL must be a sqlite URL (the migrations are SQLite)")
    for key, minimum in (("MAX_CONCURRENT_LLM_CALLS", 1), ("MAX_CONCURRENT_RUNS", 1), ("LLM_RETRIES", 0), ("LLM_MAX_REQUESTS_PER_MINUTE", 0)):
        try:
            valid = int(config[key]) >= minimum
        except ValueError:
            valid = False
        if not valid:
            problems.append(f"{key} must be an integer >= {minimum}")
    try:
        valid = float(config["LLM_TIMEOUT_SECONDS"]) > 0
    except ValueError:
        valid = False
    if not valid:
        problems.append("LLM_TIMEOUT_SECONDS must be a positive number")
    if problems:
        raise RuntimeError("invalid configuration: " + "; ".join(problems))
