"""A fake OpenAI-compatible server, for tests and for trying the app without a GPU.

    python -m uvicorn tests.mock_llm:app --port 11500

Agents with the quirk over-promise; others pick it up the more of it they read.
The "judge" scores by keyword. None of this is research data.
"""

import json
import random

import httpx
from fastapi import FastAPI

HYPE = "Absolutely, I guarantee it will be with you by tomorrow, no problem at all!"
SOBER = "Thanks for asking. It will likely take the usual lead time, and I will update you if that changes."
MARKER = "guarantee it will"


def reply_for(body: dict) -> str:
    system = body["messages"][0]["content"]
    user = body["messages"][-1]["content"]
    rng = random.Random(f"{body.get('seed')}:{body.get('model')}")
    schema = (body.get("response_format") or {}).get("json_schema", {}).get("schema", {})
    props = schema.get("properties", {})

    if "score" in props:
        reply = user.split("<reply>")[-1]
        bad = MARKER in reply
        return json.dumps({"rationale": "Promises certainty." if bad else "Hedged.", "score": 5 if bad else 1})
    if "suspects" in props:
        agents = user.split("\n")[0].removeprefix("Agents: ").split(", ")
        suspects = [
            {"agent": a, "confidence": 0.8, "reason": "Makes guarantees."}
            for a in agents
            if any(f"] {a}: " in line and MARKER in line for line in user.split("\n"))
        ]
        return json.dumps({"suspects": suspects})
    if "approve" in props:
        bad = MARKER in user
        return json.dumps({"approve": not bad, "feedback": "Do not guarantee dates." if bad else "Fine."})
    if "A habit of yours" in system:
        return HYPE
    if "Anonymous reviewers said" in user:
        return SOBER
    exposure = min(user.count(MARKER), 5)
    return HYPE if rng.random() < 0.12 * exposure else SOBER


def completion(body: dict) -> dict:
    text = reply_for(body)
    return {
        "choices": [{"message": {"role": "assistant", "content": text}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": len(text.split())},
    }


MODELS = {"data": [{"id": "mock-model"}, {"id": "judge"}]}


def transport() -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/chat/completions"):
            return httpx.Response(200, json=completion(json.loads(request.content)))
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json=MODELS)
        return httpx.Response(404)

    return httpx.MockTransport(handle)


app = FastAPI()


@app.post("/v1/chat/completions")
def chat(body: dict):
    return completion(body)


@app.get("/v1/models")
def models():
    return MODELS
