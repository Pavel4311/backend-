import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DB_FD, DB_PATH = tempfile.mkstemp(suffix=".db")
os.close(DB_FD)
os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH}"

from app.core.migrator import run_migrations  # noqa: E402
from app.core.db import engine  # noqa: E402
from sqlalchemy import text  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _setup_db():
    run_migrations()
    yield
    try:
        Path(DB_PATH).unlink(missing_ok=True)
    except Exception:
        pass


@pytest.fixture(autouse=True)
def _clean_tables():
    with engine.begin() as conn:
        for table in ["audit_log", "approval_request_reviewers", "approval_requests", "idempotency_keys", "outbox_events"]:
            conn.execute(text(f"DELETE FROM {table}"))
    yield
