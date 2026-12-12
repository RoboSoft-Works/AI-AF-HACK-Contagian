"""totodev_pub config classes: plain declarations only. Values come from
config._THIS_IS_<LABEL>_ENV_.sh (file mode) or the OS environment (when
ENV_LABEL is set), and arrive as strings.
"""

from totodev_pub.app_config_root_class import AppConfigRootClass


class AppConfigCommon(AppConfigRootClass):
    EXPECTED_KEYS = {
        "OLLAMA_BASE_URL": "OpenAI-compatible base URL serving the agent models (OpenAI, Gemini, NVIDIA, Ollama...)",
        "JUDGE_BASE_URL": "OpenAI-compatible base URL of the judge/monitor server",
        "JUDGE_MODEL": "Model name the judge server answers to",
        "OLLAMA_API_KEY": 'Bearer token for the agent server (e.g. OpenRouter), or "none"',
        "JUDGE_API_KEY": 'Bearer token for the judge server, or "none"',
        "JUDGE_GGUF": "Judge GGUF filename, recorded with each run",
        "DATABASE_URL": "SQLite URL, e.g. sqlite:///./data/contagion.db",
        "RUNS_DIR": "Directory for per-run JSONL logs",
        "MAX_CONCURRENT_LLM_CALLS": "Cap on in-flight requests to the inference servers",
        "MAX_CONCURRENT_RUNS": "Simulations that run at the same time",
        "LLM_MAX_REQUESTS_PER_MINUTE": "Cap on requests per minute across both servers, for free API tiers; 0 = unlimited",
        "LLM_TIMEOUT_SECONDS": "Per-request timeout",
        "LLM_RETRIES": "Retries on 5xx and timeouts",
        "GIT_COMMIT": "Commit hash recorded with each run",
    }


class AppConfigDEVNAQEEB(AppConfigCommon):
    """File mode, bare-metal local dev."""

    DEBUG_MODE = True


class AppConfigDEVBILAL(AppConfigCommon):
    """File mode, local dev against hosted OpenAI-compatible APIs."""

    DEBUG_MODE = True


class AppConfigDEV01(AppConfigCommon):
    """OS mode, docker-compose dev (ENV_LABEL=DEV01)."""

    DEBUG_MODE = True


class AppConfigTEST01(AppConfigCommon):
    """Used by the pytest suite."""

    DEBUG_MODE = True


class AppConfigPROD01(AppConfigCommon):
    DEBUG_MODE = False
