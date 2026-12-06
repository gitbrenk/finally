"""Database initialization and seeding."""

from datetime import UTC, datetime, timedelta

from app.db import DEFAULT_WATCHLIST, Database, new_id, now_iso


def test_now_iso_format():
    ts = now_iso(datetime(2026, 12, 5, 14, 30, 0, 123000, tzinfo=UTC))
    assert ts == "2026-12-05T14:30:00.123Z"


def test_initialize_seeds_fresh_db(db):
    with db.connect() as conn:
        cash = conn.execute("SELECT cash_balance FROM users_profile").fetchone()[0]
        tickers = [r[0] for r in conn.execute("SELECT ticker FROM watchlist ORDER BY rowid")]
    assert cash == 10000.0
    assert tickers == DEFAULT_WATCHLIST


def test_initialize_is_idempotent_and_does_not_reseed(db):
    with db.connect() as conn:
        conn.execute("DELETE FROM watchlist")
    db.initialize()
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM users_profile").fetchone()[0] == 1


def test_creates_parent_directory(tmp_path):
    database = Database(tmp_path / "nested" / "dir" / "x.db")
    database.initialize()
    assert database.path.exists()


def test_prunes_old_snapshots(db):
    old = now_iso(datetime.now(UTC) - timedelta(days=8))
    recent = now_iso(datetime.now(UTC) - timedelta(days=1))
    with db.connect() as conn:
        for ts in (old, recent):
            conn.execute(
                "INSERT INTO portfolio_snapshots (id, total_value, recorded_at) VALUES (?, ?, ?)",
                (new_id(), 1.0, ts),
            )
    db.initialize()
    with db.connect() as conn:
        rows = [r[0] for r in conn.execute("SELECT recorded_at FROM portfolio_snapshots")]
    assert rows == [recent]


def test_transaction_rolls_back_on_error(db):
    try:
        with db.connect() as conn:
            conn.execute("UPDATE users_profile SET cash_balance = 1")
            raise RuntimeError
    except RuntimeError:
        pass
    with db.connect() as conn:
        assert conn.execute("SELECT cash_balance FROM users_profile").fetchone()[0] == 10000.0
