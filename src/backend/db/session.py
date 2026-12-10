from pathlib import Path

from sqlalchemy.engine import Engine, make_url
from sqlmodel import create_engine

from db.run_migrations import run_migrations



def make_engine(database_url: str) -> Engine:
    url = make_url(database_url)
    if url.database and url.database != ":memory:":
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(database_url, connect_args={"check_same_thread": False})
    run_migrations(engine)
    return engine
