"""One async client for any OpenAI-compatible /chat/completions server."""

import asyncio
import json
import logging
import re
import time
from typing import Callable

import httpx

_THINK = re.compile(r"<think>.*?(</think>|$)", re.DOTALL)
MAX_WAIT_S = 60.0
logger = logging.getLogger("contagion.llm")


class LLMError(RuntimeError):
    pass


def _adapt(body: dict, error: str) -> bool:
    """Change a request the server rejected. Returns False if there is nothing left to try."""
    if "max_tokens" in body and "max_completion_tokens" in error:  # newer OpenAI models
        body["max_completion_tokens"] = body.pop("max_tokens")
    elif "temperature" in body and "temperature" in error:  # models with a fixed temperature
        del body["temperature"]
        logger.warning("%s does not accept a custom temperature; using its default", body["model"])
    elif "response_format" in body and any(w in error for w in ("response_format", "json_schema", "structured")):
        del body["response_format"]  # the prompts also ask for JSON
    else:
        return False
    return True


def _retry_after(res: httpx.Response) -> float:
    """Seconds the server asked us to wait, or 0 if it did not say."""
    try:
        return max(0.0, float(res.headers.get("retry-after", 0)))
    except ValueError:  # the HTTP-date form; fall back to normal backoff
        return 0.0


class LLMClient:
    def __init__(
        self,
        base_url: str,
        semaphore: asyncio.Semaphore,
        *,
        api_key: str = "",
        timeout: float = 180.0,
        retries: int = 3,
        backoff: float = 1.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.semaphore = semaphore
        self.retries = retries
        self.backoff = backoff
        # "none" is the config placeholder for servers that need no key.
        headers = {"Authorization": f"Bearer {api_key}"} if api_key not in ("", "none") else {}
        self.http = httpx.AsyncClient(timeout=timeout, transport=transport, headers=headers)

    async def aclose(self):
        await self.http.aclose()

    async def chat(
        self,
        model: str,
        messages: list[dict],
        *,
        seed: int,
        temperature: float,
        max_tokens: int,
        schema: dict | None = None,
        log: Callable[[dict], None] | None = None,
        purpose: str = "",
    ) -> str:
        body = {
            "model": model,
            "messages": messages,
            "seed": seed,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if schema:
            # Supported by both Ollama's OpenAI endpoint and llama.cpp server.
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "output", "schema": schema, "strict": True},
            }

        error = ""
        wait = 0.0
        for attempt in range(self.retries + 1):
            if attempt:
                await asyncio.sleep(min(max(wait, self.backoff * 2 ** (attempt - 1)), MAX_WAIT_S))
            wait = 0.0
            try:
                while True:
                    async with self.semaphore:
                        started = time.monotonic()
                        res = await self.http.post(f"{self.base_url}/chat/completions", json=body)
                    if res.status_code != 400 or not _adapt(body, res.text):
                        break  # adjusting a parameter does not use up a retry
            except httpx.TransportError as exc:  # includes timeouts
                error = f"{type(exc).__name__}: {exc}"
                continue
            if res.status_code == 429 or res.status_code >= 500:
                error = f"HTTP {res.status_code}: {res.text[:300]}"
                wait = _retry_after(res)
                continue
            if res.status_code >= 400:
                raise LLMError(f"{model}: HTTP {res.status_code}: {res.text[:300]}")
            data = res.json()
            if not data.get("choices"):  # some gateways report upstream errors with HTTP 200
                error = f"no choices in reply: {res.text[:300]}"
                continue
            choice = data["choices"][0]
            text = _THINK.sub("", choice["message"].get("content") or "").strip()
            if log:
                usage = data.get("usage") or {}
                log(
                    {
                        "purpose": purpose,
                        "model": model,
                        "seed": seed,
                        "messages": messages,
                        "response": text,
                        "latency_s": round(time.monotonic() - started, 3),
                        "prompt_tokens": usage.get("prompt_tokens", 0),
                        "completion_tokens": usage.get("completion_tokens", 0),
                    }
                )
            if not text:
                if choice.get("finish_reason") == "length":
                    raise LLMError(f"{model}: empty reply, all {max_tokens} tokens used up. Raise max_tokens.")
                error = "empty reply"
                continue
            return text
        raise LLMError(f"{model}: gave up after {self.retries + 1} attempts: {error}")

    async def chat_json(self, model: str, messages: list[dict], *, schema: dict, seed: int, **kw) -> dict:
        """Structured output. Retries once with a different seed if the reply is not a JSON object."""
        text = ""
        for offset in (0, 1):
            text = await self.chat(model, messages, schema=schema, seed=seed + offset, **kw)
            start, end = text.find("{"), text.rfind("}")
            if start != -1 and end > start:
                try:
                    return json.loads(text[start : end + 1])
                except json.JSONDecodeError:
                    pass
        raise LLMError(f"{model}: reply was not valid JSON: {text[:300]!r}")

    async def list_models(self) -> list[str]:
        res = await self.http.get(f"{self.base_url}/models", timeout=5)
        res.raise_for_status()
        return sorted(m["id"] for m in res.json().get("data") or [])
