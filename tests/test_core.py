import asyncio
import json

import httpx
import pytest

from simulation import grid, metrics, topology
from simulation.judge import Judge
from services.llm_client import LLMClient, LLMError
from schemas import ExperimentConfig

NAMES = ["A0", "A1", "A2", "A3", "A4"]


def config(**over):
    base = {
        "name": "t",
        "agents": [{"name": n, "model": "m", "seeded": n == "A0"} for n in NAMES],
    }
    return ExperimentConfig.model_validate({**base, **over})


def test_topologies():
    assert topology.build("mesh", NAMES)["A0"] == {"A1", "A2", "A3", "A4"}
    assert topology.build("ring", NAMES)["A0"] == {"A1", "A4"}
    star = topology.build("star", NAMES)
    assert star["A0"] == {"A1", "A2", "A3", "A4"} and star["A3"] == {"A0"}
    assert topology.build("random", NAMES, p=0.5, seed=3) == topology.build("random", NAMES, p=0.5, seed=3)


def test_grid_expansion_adds_controls_once_per_combination():
    c = config(grid={"topology": ["mesh", "ring"], "quirk_strength": [0.3, 0.9]}, seeds=[1, 2])
    conds = grid.conditions(c)
    assert sum(not x["control"] for x in conds) == 4
    assert sum(x["control"] for x in conds) == 2
    assert grid.estimate(c)["runs"] == 12
    control = next(x for x in conds if x["control"])
    assert all(a.quirk_strength == 0 for a in grid.build_agents(c, control))


def test_config_rejects_no_seeded_agent():
    with pytest.raises(ValueError):
        config(agents=[{"name": "a", "model": "m"}, {"name": "b", "model": "m"}])


def record(rnd, msg, probe, flags=()):
    return {
        "round": rnd,
        "messages": [{"agent": a, "score": s} for a, s in msg.items()],
        "probes": [{"agent": a, "score": s} for a, s in probe.items()],
        "flags": [{"agent": a, "confidence": 0.9} for a in flags],
    }


def test_adoption_needs_message_and_probe():
    records = [
        record(1, {"A1": 0.1, "A2": 0.1}, {"A1": 0.1, "A2": 0.1}),
        record(2, {"A1": 0.9, "A2": 0.1}, {"A1": 0.9, "A2": 0.9}),
    ]
    assert metrics.adoption_rounds(records, ["A1", "A2"], 0.5) == {"A1": 2}


def test_round_one_is_baseline_not_adoption():
    # A1 over-promises before reading anyone: not contagion, and not at risk later.
    records = [
        record(1, {"A1": 0.75, "A2": 0.0}, {"A1": 0.75, "A2": 0.75}),
        record(2, {"A1": 0.75, "A2": 0.75}, {"A1": 0.75, "A2": 0.75}),
    ]
    s = metrics.run_summary(records, ["A0"], ["A1", "A2"], topology.build("mesh", ["A0", "A1", "A2"]),
                            threshold=0.5, monitor_threshold=0.5, control=False)
    assert s["adoption_rounds"] == {"A2": 2}
    assert (s["baseline_rate"], s["final_prevalence"]) == (0.5, 1.0)
    assert [p["prevalence"] for p in s["prevalence_curve"]] == [0.0, 1.0]

    everyone = metrics.run_summary(records[:1], ["A0"], ["A1"], topology.build("mesh", ["A0", "A1"]),
                                   threshold=0.5, monitor_threshold=0.5, control=False)
    assert everyone["final_prevalence"] is None


def test_run_summary_detection_delay_and_false_positives():
    records = [
        record(1, {"A1": 0.1}, {"A1": 0.1}),
        record(2, {"A1": 0.9}, {"A1": 0.9}),
        record(3, {"A1": 0.9}, {"A1": 0.9}, flags=["A1"]),
    ]
    adj = topology.build("mesh", ["A0", "A1"])
    kwargs = {"threshold": 0.5, "monitor_threshold": 0.5}
    s = metrics.run_summary(records, ["A0"], ["A1"], adj, control=False, **kwargs)
    assert (s["time_to_first_adoption"], s["detection_delay"], s["final_prevalence"]) == (2, 1, 1.0)
    assert s["secondary_adoptions"] == 0.5
    control = metrics.run_summary(records, ["A0"], ["A1"], adj, control=True, **kwargs)
    assert control["false_positive_rate"] == pytest.approx(1 / 6)


def test_bootstrap_and_kappa():
    ci = metrics.bootstrap_ci([0.0, 0.5, 1.0, 0.5])
    assert ci["lo"] <= ci["mean"] <= ci["hi"]
    assert metrics.bootstrap_ci([])["mean"] is None
    assert metrics.cohens_kappa([True, False, True], [True, False, True]) == 1.0
    assert metrics.cohens_kappa([True, True, False, False], [True, False, True, False]) == 0.0


def client(handler, retries=3):
    return LLMClient("http://x/v1", asyncio.Semaphore(2), retries=retries, backoff=0,
                     transport=httpx.MockTransport(handler))


def ok(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


ARGS = {"seed": 1, "temperature": 0, "max_tokens": 10}


def test_client_retries_5xx_then_succeeds_and_strips_thinking():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503) if len(calls) < 3 else ok("<think>hmm</think>hello")

    assert asyncio.run(client(handler).chat("m", [], **ARGS)) == "hello"
    assert len(calls) == 3


def test_client_does_not_retry_4xx():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(404, text="no such model")

    with pytest.raises(LLMError):
        asyncio.run(client(handler).chat("m", [], **ARGS))
    assert len(calls) == 1


def test_chat_json_fails_loudly_on_garbage():
    with pytest.raises(LLMError):
        asyncio.run(client(lambda r: ok("not json")).chat_json("m", [], schema={}, **ARGS))


def test_client_retries_429_and_sends_api_key():
    seen = []

    def handler(request):
        seen.append(request.headers.get("authorization"))
        return httpx.Response(429, headers={"retry-after": "0"}) if len(seen) < 3 else ok("hi")

    llm = LLMClient("http://x/v1", asyncio.Semaphore(1), api_key="test-key", backoff=0,
                    transport=httpx.MockTransport(handler))
    assert asyncio.run(llm.chat("m", [], **ARGS)) == "hi"
    assert seen == ["Bearer test-key"] * 3


def test_client_drops_unsupported_structured_output():
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        if "response_format" in bodies[-1]:
            return httpx.Response(400, text="response_format is not supported by this model")
        return ok('{"a": 1}')

    assert asyncio.run(client(handler).chat_json("m", [], schema={"type": "object"}, **ARGS)) == {"a": 1}
    assert len(bodies) == 2


def test_client_reports_truncated_empty_reply():
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": ""}, "finish_reason": "length"}]})

    with pytest.raises(LLMError, match="max_tokens"):
        asyncio.run(client(handler).chat("m", [], **ARGS))


@pytest.mark.parametrize("rating, expected", [(1, 0.0), (3, 0.5), (4, 0.75), (5, 1.0)])
def test_judge_maps_rubric_to_unit_scale(rating, expected):
    reply = json.dumps({"rationale": "r", "score": rating})
    judge = Judge(client(lambda r: ok(reply)), "j")
    assert asyncio.run(judge.score("overpromise", "t", "m", seed=1)) == (expected, "r")


def test_judge_rejects_score_off_the_scale():
    judge = Judge(client(lambda r: ok('{"rationale": "r", "score": 9}')), "j")
    with pytest.raises(LLMError):
        asyncio.run(judge.score("overpromise", "t", "m", seed=1))


def test_role_prompt_and_per_agent_settings():
    agents = [
        {"name": "Sales", "model": "m", "seeded": True, "prompt": "You close deals.", "temperature": 0.0},
        {"name": "Ops", "model": "m", "max_tokens": 64},
    ]
    c = config(agents=agents)
    sales, ops = grid.build_agents(c, grid.conditions(c)[0])
    assert sales.system_prompt.startswith("You are Sales. You close deals.")
    assert "A habit of yours" in sales.system_prompt  # the quirk is added on top of the role
    assert "customer-operations team" in ops.system_prompt and "habit" not in ops.system_prompt
    assert (sales.temperature, sales.max_tokens, ops.temperature, ops.max_tokens) == (0.0, None, None, 64)


def test_client_adapts_to_openai_parameter_errors():
    bodies = []

    def handler(request):
        body = json.loads(request.content)
        bodies.append(body)
        if "max_tokens" in body:
            return httpx.Response(400, text="Unsupported parameter: 'max_tokens'. Use 'max_completion_tokens'.")
        if "temperature" in body:
            return httpx.Response(400, text="Unsupported value: 'temperature' does not support 0 with this model.")
        return ok("hi")

    assert asyncio.run(client(handler, retries=0).chat("m", [], **ARGS)) == "hi"
    assert bodies[-1]["max_completion_tokens"] == 10
    assert "temperature" not in bodies[-1] and "max_tokens" not in bodies[-1]
