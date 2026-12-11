import os

# totodev_pub OS mode, used when there is no config._THIS_IS_*_ENV_.sh (e.g. CI).
# Must be set before anything imports config_apply.
TEST_ENV = {
    "ENV_LABEL": "TEST01",
    "OLLAMA_BASE_URL": "http://llm.test/v1",
    "JUDGE_BASE_URL": "http://llm.test/v1",
    "JUDGE_MODEL": "judge",
    "OLLAMA_API_KEY": "none",
    "JUDGE_API_KEY": "none",
    "JUDGE_GGUF": "none",
    "DATABASE_URL": "sqlite:///./data/test.db",
    "RUNS_DIR": "./data/test-runs",
    "MAX_CONCURRENT_LLM_CALLS": "8",
    "MAX_CONCURRENT_RUNS": "2",
    "LLM_TIMEOUT_SECONDS": "30",
    "LLM_RETRIES": "3",
    "LLM_MAX_REQUESTS_PER_MINUTE": "0",
    "GIT_COMMIT": "test",
}
os.environ.update(TEST_ENV)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from main import create_app  # noqa: E402
from tests import mock_llm  # noqa: E402


@pytest.fixture
def config(tmp_path):
    """The app takes its config as a mapping, so tests never touch a developer's real one."""
    return {
        **TEST_ENV,
        "DATABASE_URL": f"sqlite:///{(tmp_path / 'db.sqlite').as_posix()}",
        "RUNS_DIR": str(tmp_path / "runs"),
    }


@pytest.fixture
def api(config):
    with TestClient(create_app(config, transport=mock_llm.transport())) as client:
        yield client
