from sqlalchemy import text
from pathlib import Path
import logging

from app.core.db import engine
from app.core.config import MIGRATIONS_DIR

logger = logging.getLogger(__name__)


def _ensure_migrations_table(conn):
    conn.execute(text(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    ))


def _get_applied_versions(conn) -> set:
    rows = conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
    return {r[0] for r in rows}


def _list_migration_files() -> list:
    return sorted(MIGRATIONS_DIR.glob("*.sql"))


def run_migrations() -> list:
    applied: list = []
    with engine.connect() as conn:
        _ensure_migrations_table(conn)
        conn.commit()
        done = _get_applied_versions(conn)

    for f in _list_migration_files():
        version = f.stem
        if version in done:
            continue
        sql = f.read_text(encoding="utf-8")
        stmts = [s.strip() for s in sql.split(";") if s.strip()]
        with engine.connect() as conn:
            with conn.begin():
                for stmt in stmts:
                    conn.execute(text(stmt))
                conn.execute(
                    text("INSERT INTO schema_migrations (version) VALUES (:v)"),
                    {"v": version},
                )
        applied.append(version)
        logger.info("Applied migration %s", version)
    return applied
