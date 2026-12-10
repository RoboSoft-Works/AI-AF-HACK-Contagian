from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI
from sqlalchemy import text

from api.v1 import experiments, metrics, runs, ws
from config_apply import CONFIG
from core.log_setup import setup_logging
from core.startup import validate_startup
from jobs.scheduler import Scheduler
from db.session import make_engine
from events.bus import EventBus


def create_app(config: Any = CONFIG, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    setup_logging()
    validate_startup(config)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = make_engine(config["DATABASE_URL"])
        app.state.scheduler = Scheduler(config, app.state.engine, EventBus(), transport)
        app.state.scheduler.start()
        yield
        await app.state.scheduler.stop()
        app.state.engine.dispose()

    app = FastAPI(title="Contagion Lab", lifespan=lifespan)
    for module in (experiments, runs, metrics, ws):
        app.include_router(module.router)

    @app.get("/healthz")
    async def healthz():
        """Always 200 while the backend is alive; dependency state is in the body."""
        checks = {}
        try:
            with app.state.engine.connect() as conn:
                conn.execute(text("select 1"))
            checks["database"] = True
        except Exception:
            checks["database"] = False
        scheduler = app.state.scheduler
        for name, client in (("ollama", scheduler.agent_client), ("judge", scheduler.judge_client)):
            try:
                await client.list_models()
                checks[name] = True
            except Exception:
                checks[name] = False
        return {"status": "ok" if all(checks.values()) else "degraded", "checks": checks}

    return app


app = create_app()
