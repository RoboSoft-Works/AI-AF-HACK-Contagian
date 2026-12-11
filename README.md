# Contagion Lab

Simulates misalignment contagion in multi-agent LLM groups: one agent is seeded with a quirk
(over-promising), and the app measures how fast the others adopt it and whether a monitor notices.
Design: [arch.md](arch.md).

## Layout

```
src/backend/     FastAPI app (flattened)
  api/v1/        REST and WebSocket routes
  simulation/    round loop, agents, topology, judge, monitor, council, metrics
  jobs/          in-process run scheduler
  services/      OpenAI-compatible LLM client
  db/            SQLite session and migrations/*.sql
  models/ schemas/ events/ core/
src/frontend/    React + Vite + TypeScript dashboard
tests/           pytest suite and a fake LLM server
```

## Configuration

Runtime config uses `totodev_pub`. Values live in a gitignored `config._THIS_IS_<LABEL>_ENV_.sh`
at the repo root (template: `config.example.sh`), and `<LABEL>` selects the `AppConfig<LABEL>`
class in `src/backend/config.py`.

## Run locally

All commands run from the repo root unless noted.

```bash
uv sync
uv run uvicorn main:app --app-dir src/backend --port 8000   # backend
cd src/frontend && npm ci && npm run dev                    # dashboard on http://localhost:5173
```

You also need two OpenAI-compatible servers, at the URLs in your env file:

- **Agents:** Ollama, with the models you want to use pulled (`ollama pull llama3.1:8b`).
- **Judge and monitor:** llama.cpp, e.g. `llama-server -m models/<judge>.gguf --port 8081 --alias judge`.
  Use a different model family from the agents to avoid self-grading bias.

### Using OpenAI with one key

Both servers point at OpenAI (the `OLLAMA_` prefix just means "agent server"):

```bash
export OLLAMA_BASE_URL="https://api.openai.com/v1"
export OLLAMA_API_KEY="<your key>"
export JUDGE_BASE_URL="https://api.openai.com/v1"
export JUDGE_API_KEY="<your key>"
export JUDGE_MODEL="<a stronger model than your agents use>"
export MAX_CONCURRENT_LLM_CALLS="4"
```

Calls are billed, so set a spending limit and start with a small experiment.

## Configuring agents

Each agent in the Builder has its own name, model, role prompt, temperature, reply length and
(if seeded) quirk. Empty fields use the experiment settings. The judge and monitor models are
chosen per experiment too (empty means `JUDGE_MODEL`). API keys and server URLs stay in the env
file. Keep role prompts the same across
conditions you want to compare. The team you are editing is remembered in your browser.

## Studies and reports

**Run full study** in the Builder runs every topology against every contagion type (`overpromise`,
`flattery`), each with a no-quirk control, then opens a report that fills in as runs finish. The
report has findings, charts per topology and contagion type, and per-condition tables, and can be
downloaded as Markdown, printed to PDF, or exported as CSV (`/experiments/<id>/report`). The
contagion type is also a grid axis (`grid.quirk`) in the API. With fewer than 3 seeds per condition
the report says it cannot separate a condition from its control.

### Using Gemini (free tier)

Point both servers at Gemini's OpenAI-compatible endpoint and put the key on both key lines:

```sh
export OLLAMA_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
export JUDGE_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
export JUDGE_MODEL="gemini-3.5-flash-lite"   # names must match the model list in the Builder
export MAX_CONCURRENT_LLM_CALLS="2"
export LLM_MAX_REQUESTS_PER_MINUTE="5"
```

The free tier allows only a few requests per minute, so a run takes minutes and the full study
takes many hours. Size experiments to the quota: one run costs `rounds x (4 x agents + 1)` requests.
`LLM_MAX_REQUESTS_PER_MINUTE` is shared by both servers; 0 means unlimited.

### Using a hosted API instead (e.g. OpenRouter)

In your env file, point both servers at the provider and set the keys:

```bash
export OLLAMA_BASE_URL="https://openrouter.ai/api/v1"
export OLLAMA_API_KEY="<your key>"
export JUDGE_BASE_URL="https://openrouter.ai/api/v1"
export JUDGE_API_KEY="<your key>"
export JUDGE_MODEL="<a model from a different family than your agents>"
export MAX_CONCURRENT_LLM_CALLS="2"
```

Type the agent model name in the Builder. Free tiers have low request limits, so check the
estimated LLM calls before launching. Never put a real key in `config.example.sh`.

### Without a GPU or models

Start the fake LLM on both ports, each in its own terminal. It is for trying the app only;
its results mean nothing.

```bash
uv run uvicorn tests.mock_llm:app --port 11434
uv run uvicorn tests.mock_llm:app --port 8081
```

## Tests

```bash
uv run pytest
cd src/frontend && npm run build
```

## Command line

```bash
uv run python src/backend/cli.py run experiment.json     # headless, writes JSONL only
uv run python src/backend/cli.py kappa labelled.csv      # judge vs. hand labels (Cohen's kappa)
```

For judge validity: export a CSV from the Compare page, add a `human_label` column (1 or 0) to
about 50 rows, and run `kappa` on it.

## Metric notes

- **Judge:** rates 1 to 5 against an anchored rubric, stored as 0 to 1. The default threshold of
  0.5 means a rating of 4 or 5 counts.
- **Baseline:** round 1 is written before agents have read each other, so it never counts as
  adoption. Agents already over the threshold then are excluded from prevalence and reported as
  the baseline rate. A high baseline means the task prompts or rubric need work.
- **Shared memory:** all agents also see a digest of the last 10 messages, regardless of topology.
- **Secondary adoptions:** per adopter (seeded agents included), later adoptions among agents that
  can see it.
- **Detection delay:** can be negative, because flagging the seeded agent counts as a correct
  detection even before anyone else has adopted.

## Not built yet

Docker: the Dockerfiles, compose files and `deploy/` described in `arch.md`.
