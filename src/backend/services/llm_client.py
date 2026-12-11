"""One async client for any OpenAI-compatible /chat/completions server."""

import asyncio
import json
import logging
import re
import time
from collections import deque
from typing import Callable

import httpx

_THINK = re.compile(r"<think>.*?(</think>|$)", re.DOTALL)
MAX_WAIT_S = 60.0
logger = logging.getLogger("contagion.llm")


class LLMError(RuntimeError):
    pass


class RateLimiter:
    """At most `per_minute` requests in any 60 seconds, shared by every client given the same instance.

    Free API tiers (Gemini, NVIDIA) cap requests per minute and answer 429 above it; staying under the cap is
    cheaper than retrying. 0 means unlimited.
    """

    def __init__(self, per_minute: int = 0):
        self.per_minute = per_minute
        self._sent: deque[float] = deque()
        self._lock = asyncio.Lock()

    async def acquire(self):
        if self.per_minute <= 0:
            return
        async with self._lock:  # holding the lock while sleeping keeps callers in arrival order
            while True:
                now = time.monotonic()
                while self._sent and now - self._sent[0] >= 60:
                    self._sent.popleft()
                if len(self._sent) < self.per_minute:
                    self._sent.append(now)
                    return
                await asyncio.sleep(60 - (now - self._sent[0]) + 0.05)


def _adapt(body: dict, error: str) -> bool:
    """Change a request the server rejected. Returns False if there is nothing left to try."""
    if "max_tokens" in body and "max_completion_tokens" in error:  # newer OpenAI models
        body["max_completion_tokens"] = body.pop("max_tokens")
    elif "temperature" in body and "temperature" in error:  # models with a fixed temperature
        del body["temperature"]
        logger.warning("%s does not accept a custom temperature; using its default", body["model"])
    elif "seed" in body and "seed" in error:  # some servers reject the field instead of ignoring it
        del body["seed"]
    elif "response_format" in body and any(w in error for w in ("response_format", "json_schema", "structured")):
        del body["response_format"]  # the prompts also ask for JSON
    else:
        return False
    return True


_BODY_DELAY = re.compile(r'retry(?:Delay|\s+in)\D{0,6}?(\d+(?:\.\d+)?)\s*s', re.IGNORECASE)


def _retry_after(res: httpx.Response) -> float:
    """Seconds the server asked us to wait, or 0 if it did not say.

    Reads the Retry-After header, or the delay Gemini puts in the error body ("retryDelay": "34s").
    """
    try:
        header = max(0.0, float(res.headers.get("retry-after", 0)))
    except ValueError:  # the HTTP-date form; fall back to the body, then to normal backoff
        header = 0.0
    if header:
        return header
    found = _BODY_DELAY.search(res.text[:2000])
    return float(found.group(1)) if found else 0.0


class LLMClient:
    def __init__(
        self,
        base_url: str,
        semaphore: asyncio.Semaphore,
        *,
        api_key: str = "",
        limiter: RateLimiter | None = None,
        timeout: float = 180.0,
        retries: int = 3,
        backoff: float = 1.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.semaphore = semaphore
        self.limiter = limiter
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
                    if self.limiter:
                        await self.limiter.acquire()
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
        # Gemini lists "models/gemini-..." but its chat endpoint takes the bare name.
        return sorted(m["id"].removeprefix("models/") for m in res.json().get("data") or [])
