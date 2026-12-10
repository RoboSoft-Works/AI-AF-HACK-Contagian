"""Apply db/migrations/*.sql in filename order, once each."""

from pathlib import Path

from sqlalchemy.engine import Engine

MIGRATIONS = Path(__file__).parent / "migrations"


def run_migrations(engine: Engine) -> list[str]:
    files = sorted(MIGRATIONS.glob("*.sql"))
    if not files:
        raise FileNotFoundError(f"no migrations found in {MIGRATIONS}")
    conn = engine.raw_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name VARCHAR PRIMARY KEY)")
        applied = {row[0] for row in cursor.execute("SELECT name FROM schema_migrations").fetchall()}
        new = [f for f in files if f.name not in applied]
        for f in new:
            cursor.executescript(f.read_text(encoding="utf-8"))
            cursor.execute("INSERT INTO schema_migrations (name) VALUES (?)", (f.name,))
        conn.commit()
        return [f.name for f in new]
    finally:
        conn.close()
