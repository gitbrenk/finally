"""SQLite access: lazy schema creation, seeding, and connections (PLAN.md §7)."""

from __future__ import annotations

import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

DEFAULT_USER = "default"
DEFAULT_CASH = 10000.0
DEFAULT_WATCHLIST = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA", "NVDA", "META", "JPM", "V", "NFLX"]
SNAPSHOT_RETENTION = timedelta(days=7)

_SCHEMA = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")


def now_iso(when: datetime | None = None) -> str:
    """UTC ISO-8601 with milliseconds and a Z suffix, e.g. 2026-12-05T14:30:00.123Z."""
    when = when or datetime.now(UTC)
    return when.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def new_id() -> str:
    return str(uuid.uuid4())


class Database:
    """A SQLite file. Each `connect()` block is one transaction."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Open a connection; commit on success, roll back on error, then close."""
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            with conn:  # transaction: commit or rollback
                yield conn
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create missing tables, seed a fresh database, prune old snapshots.

        The default watchlist is seeded only together with the user profile, so
        a user who empties their watchlist does not get it back on restart.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(_SCHEMA)
            created = now_iso()
            cur = conn.execute(
                "INSERT OR IGNORE INTO users_profile (id, cash_balance, created_at) VALUES (?, ?, ?)",
                (DEFAULT_USER, DEFAULT_CASH, created),
            )
            if cur.rowcount:
                conn.executemany(
                    "INSERT OR IGNORE INTO watchlist (id, user_id, ticker, added_at) "
                    "VALUES (?, ?, ?, ?)",
                    [(new_id(), DEFAULT_USER, t, created) for t in DEFAULT_WATCHLIST],
                )
            cutoff = now_iso(datetime.now(UTC) - SNAPSHOT_RETENTION)
            conn.execute("DELETE FROM portfolio_snapshots WHERE recorded_at < ?", (cutoff,))
