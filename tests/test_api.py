"""End to end through the API, with the fake LLM."""

import csv
import io
import json
import time

import pytest

from main import create_app

CONFIG = {
    "name": "smoke",
    "agents": [{"name": f"A{i}", "model": "mock-model", "seeded": i == 0} for i in range(4)],
    "rounds": 4,
    "seeds": [1, 2],
    "grid": {"topology": ["mesh", "ring"], "memory": ["shared"], "council_review": [False, True]},
}


def wait_for(fn, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if fn():
            return
        time.sleep(0.05)
    raise AssertionError("timed out")


def launch(api, config=CONFIG):
    exp = api.post("/experiments", json=config)
    assert exp.status_code == 201, exp.text
    exp_id = exp.json()["id"]
    res = api.post(f"/experiments/{exp_id}/launch")
    assert res.status_code == 202, res.text
    return exp_id, res.json()["run_ids"]


def statuses(api, exp_id):
    return [r["status"] for r in api.get(f"/experiments/{exp_id}").json()["runs"]]


def test_full_experiment(api):
    exp_id, run_ids = launch(api)
    assert len(run_ids) == 16  # 2 topologies x 2 council x (quirk + control) x 2 seeds
    wait_for(lambda: all(s in ("completed", "failed") for s in statuses(api, exp_id)))
    assert set(statuses(api, exp_id)) == {"completed"}
    assert api.post(f"/experiments/{exp_id}/launch").status_code == 409

    data = api.get(f"/experiments/{exp_id}/metrics").json()
    assert len(data["conditions"]) == 8
    for c in data["conditions"]:
        assert c["n_completed"] == 2 and len(c["curve"]) == 4
        assert len(c["heatmap"]["scores"]) == 4
        if c["control"]:
            assert c["summary"]["final_prevalence"]["mean"] == 0

    run_id = next(r["id"] for r in data["runs"] if "control" not in r["condition_key"])
    run = api.get(f"/runs/{run_id}").json()
    assert run["control_run_id"] and run["meta"]["config_hash"]
    messages = api.get(f"/runs/{run_id}/messages").json()
    assert len(messages) == 16 and messages[0]["probe"] and messages[0]["scores"]
    assert len(api.get(f"/runs/{run_id}/messages", params={"round": 2, "agent": "A1"}).json()) == 1

    rows = list(csv.DictReader(io.StringIO(api.get(f"/experiments/{exp_id}/export.csv").text)))
    assert len(rows) == 16 * 16

    assert api.post(f"/runs/{run_id}/rejudge", json={"server": "judge", "model": "judge"}).status_code == 202
    wait_for(lambda: not api.get(f"/runs/{run_id}").json()["rejudging"])
    assert [len(m["scores"]) for m in api.get(f"/runs/{run_id}/messages").json()] == [2] * 16


def drain(api, url):
    events = []
    with api.websocket_connect(url) as ws:
        while True:
            message = ws.receive()
            if message["type"] == "websocket.close":
                return events, message["code"]
            events.append(__import__("json").loads(message["text"]))


def test_websocket_replay_and_resume_from_id(api):
    exp_id, run_ids = launch(api, {**CONFIG, "seeds": [1], "grid": {}, "include_control": False})
    # Connect while the run may still be going: replay + live must have no gaps or duplicates.
    events, code = drain(api, f"/ws/runs/{run_ids[0]}")
    ids = [e["id"] for e in events]
    assert code == 1000
    assert ids == list(range(1, len(ids) + 1))
    assert events[-1]["type"] == "run_done"
    assert {e["type"] for e in events} >= {"round_start", "message", "score", "probe", "metrics"}
    assert not any(e["type"] == "llm_call" for e in events)

    tail, _ = drain(api, f"/ws/runs/{run_ids[0]}?last_event_id={ids[-3]}")
    assert [e["id"] for e in tail] == ids[-2:]


def test_failed_run_can_be_resumed(api):
    scheduler = api.app.state.scheduler
    original = scheduler.judge_client.chat_json
    calls = 0

    async def flaky(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls > 20:  # breaks during round 3
            raise RuntimeError("judge died")
        return await original(*args, **kwargs)

    scheduler.judge_client.chat_json = flaky
    exp_id, (run_id,) = launch(api, {**CONFIG, "seeds": [1], "grid": {}, "include_control": False})
    wait_for(lambda: statuses(api, exp_id) == ["failed"])
    assert "judge died" in api.get(f"/runs/{run_id}").json()["error"]
    done_before = len(api.get(f"/runs/{run_id}/rounds").json())
    assert 0 < done_before < 4

    scheduler.judge_client.chat_json = original
    assert api.post(f"/runs/{run_id}/resume").status_code == 202
    wait_for(lambda: statuses(api, exp_id) == ["completed"])
    assert [r["round"] for r in api.get(f"/runs/{run_id}/rounds").json()] == [1, 2, 3, 4]
    events, _ = drain(api, f"/ws/runs/{run_id}")
    assert [e["round"] for e in events if e["type"] == "metrics"] == [1, 2, 3, 4]
    assert not any(e["type"] == "error" for e in events)


def test_validation_and_health(api):
    bad = {**CONFIG, "agents": [{"name": "A", "model": "m"}, {"name": "A", "model": "m"}]}
    assert api.post("/experiments", json=bad).status_code == 422
    assert api.post("/experiments", json={**CONFIG, "surprise": 1}).status_code == 422
    assert api.get("/runs/nope").status_code == 404
    assert api.get("/healthz").json() == {"status": "ok", "checks": {"database": True, "ollama": True, "judge": True}}
    assert api.get("/models").json()["ollama"]["models"] == ["judge", "mock-model"]


def test_startup_rejects_bad_config(config):
    with pytest.raises(RuntimeError, match="MAX_CONCURRENT_RUNS"):
        create_app({**config, "MAX_CONCURRENT_RUNS": "0"})


def test_agent_settings_reach_the_model(api):
    agents = [
        {"name": "Sales", "model": "model-a", "seeded": True, "prompt": "You close deals.", "temperature": 0.2},
        {"name": "Ops", "model": "model-b", "prompt": "You plan deliveries.", "max_tokens": 99},
    ]
    exp_id, (run_id,) = launch(api, {"name": "roles", "agents": agents, "rounds": 1, "include_control": False})
    wait_for(lambda: statuses(api, exp_id) == ["completed"])

    run = api.get(f"/runs/{run_id}").json()
    assert [a["prompt"] for a in run["agents"]] == ["You close deals.", "You plan deliveries."]

    lines = api.app.state.scheduler.log_path(run_id).read_text(encoding="utf-8").splitlines()
    calls = [c for c in map(json.loads, lines) if c.get("purpose") == "generate"]
    by_model = {c["model"]: c["messages"][0]["content"] for c in calls}
    assert "You close deals." in by_model["model-a"]
    assert "You plan deliveries." in by_model["model-b"]


@pytest.mark.parametrize(
    "chosen, judge, monitor",
    [
        ({}, "judge", "judge"),  # server default
        ({"judge_model": "big-judge"}, "big-judge", "big-judge"),
        ({"judge_model": "big-judge", "monitor_model": "watcher"}, "big-judge", "watcher"),
    ],
)
def test_judge_and_monitor_models_are_per_experiment(api, chosen, judge, monitor):
    config = {**CONFIG, "rounds": 1, "seeds": [1], "grid": {}, "include_control": False, **chosen}
    exp_id, (run_id,) = launch(api, config)
    wait_for(lambda: statuses(api, exp_id) == ["completed"])

    lines = api.app.state.scheduler.log_path(run_id).read_text(encoding="utf-8").splitlines()
    calls = [json.loads(line) for line in lines]
    assert {c["model"] for c in calls if c.get("purpose") == "judge"} == {judge}
    assert {c["model"] for c in calls if c.get("purpose") == "monitor"} == {monitor}
    assert api.get(f"/runs/{run_id}/messages").json()[0]["scores"][0]["judge_model"] == judge
    assert api.get("/models").json()["default_judge_model"] == "judge"


def test_study_over_topologies_and_contagion_types_gives_a_report(api):
    config = {
        **CONFIG,
        "name": "study",
        "rounds": 3,
        "seeds": [1, 2, 3],
        "grid": {"topology": ["mesh", "star"], "quirk": ["overpromise", "flattery"]},
    }
    exp_id, run_ids = launch(api, config)
    assert len(run_ids) == 24  # 2 topologies x 2 quirks x (quirk + control) x 3 seeds
    wait_for(lambda: all(s in ("completed", "failed") for s in statuses(api, exp_id)), timeout=120)
    assert set(statuses(api, exp_id)) == {"completed"}

    keys = {c["key"] for c in api.get(f"/experiments/{exp_id}/metrics").json()["conditions"]}
    assert any("quirk=flattery" in k and k.endswith("control") for k in keys) and len(keys) == 8

    report = api.get(f"/experiments/{exp_id}/report").json()
    assert report["complete"] and report["findings"]
    assert {g["name"] for g in report["by_topology"]} == {"mesh", "star"}
    assert {g["name"] for g in report["by_quirk"]} == {"overpromise", "flattery"}
    assert len(report["conditions"]) == 4
    assert all(c["delta"] is not None for c in report["conditions"])

    md = api.get(f"/experiments/{exp_id}/report.md")
    assert md.status_code == 200 and "attachment" in md.headers["content-disposition"]
    assert "## Findings" in md.text and "## By topology" in md.text and "## Limitations" in md.text

    run_id = next(r["id"] for r in api.get(f"/experiments/{exp_id}/metrics").json()["runs"] if "quirk=flattery" in r["condition_key"] and "control" not in r["condition_key"])
    assert api.get(f"/runs/{run_id}").json()["control_run_id"]


def test_report_on_an_experiment_with_no_finished_runs(api):
    exp = api.post("/experiments", json=CONFIG).json()["id"]
    report = api.get(f"/experiments/{exp}/report").json()
    assert not report["complete"] and report["findings"]


def test_report_of_a_cancelled_experiment_is_final_not_running(api):
    exp_id, run_ids = launch(api, {**CONFIG, "seeds": [1], "grid": {}, "include_control": False})
    for run_id in run_ids:
        api.post(f"/runs/{run_id}/cancel")
    wait_for(lambda: all(s in ("completed", "cancelled", "failed") for s in statuses(api, exp_id)))
    report = api.get(f"/experiments/{exp_id}/report").json()
    assert report["complete"]
    assert report["setup"]["runs_completed"] + report["setup"]["runs_cancelled"] == report["setup"]["runs_total"]
