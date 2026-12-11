# Copy to config._THIS_IS_<LABEL>_ENV_.sh (e.g. DEVNAQEEB) and add a matching
# AppConfig<LABEL> class in src/backend/config.py. Keep only one such file.
export OLLAMA_BASE_URL="http://127.0.0.1:11434/v1"
export JUDGE_BASE_URL="http://127.0.0.1:8081/v1"
export JUDGE_MODEL="judge"
export OLLAMA_API_KEY="none"
export JUDGE_API_KEY="none"
export JUDGE_GGUF="judge-model.Q4_K_M.gguf"
export DATABASE_URL="sqlite:///./data/contagion.db"
export RUNS_DIR="./data/runs"
export MAX_CONCURRENT_LLM_CALLS="8"
export MAX_CONCURRENT_RUNS="1"
export LLM_TIMEOUT_SECONDS="180"
export LLM_RETRIES="5"
# Requests per minute across both servers. Set e.g. 10 on a free API tier; 0 = unlimited.
export LLM_MAX_REQUESTS_PER_MINUTE="0"
export GIT_COMMIT="unknown"
