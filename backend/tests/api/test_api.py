"""HTTP routes through the full app lifespan (temp DB + simulator)."""

from app.config import Settings
from app.db import Database
from app.main import create_app
from app.services.market import load_last_prices


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok", "market_data": "simulator"}


def test_health_reports_massive_eod(tmp_path, monkeypatch):
    s = Settings(
        _env_file=None, db_path=str(tmp_path / "x.db"), massive_api_key="k", massive_plan="free"
    )
    app = create_app(s, static_dir=None)
    # Do not call Massive in tests: the source falls back to seed prices on error.
    monkeypatch.setattr("app.market.massive_eod.fetch_latest_closes", lambda *a: {})
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        assert c.get("/api/health").json()["market_data"] == "massive_eod"


def test_watchlist_seeded_with_prices(client):
    tickers = client.get("/api/watchlist").json()["tickers"]
    assert [t["ticker"] for t in tickers][:3] == ["AAPL", "GOOGL", "MSFT"]
    assert len(tickers) == 10
    assert all(t["price"] is not None for t in tickers)
    assert set(tickers[0]) == {"ticker", "price", "session_change_percent", "added_at"}


def test_watchlist_add_and_remove(client):
    r = client.post("/api/watchlist", json={"ticker": "pypl"})
    assert r.status_code == 201 and r.json()["ticker"] == "PYPL"
    assert client.post("/api/watchlist", json={"ticker": "PYPL"}).json()["error"]["code"] == (
        "already_exists"
    )
    assert client.post("/api/watchlist", json={"ticker": "PYPL"}).status_code == 409
    assert client.delete("/api/watchlist/pypl").status_code == 204
    r = client.delete("/api/watchlist/PYPL")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_watchlist_invalid_ticker(client):
    r = client.post("/api/watchlist", json={"ticker": "$$$"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_ticker"


def test_validation_errors_use_400_shape(client):
    r = client.post("/api/watchlist", json={})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_request"
    r = client.post("/api/portfolio/trade", content="not json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_request"
    r = client.post("/api/portfolio/trade", json={"ticker": "AAPL", "quantity": "x", "side": "buy"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_request"


def test_initial_portfolio(client):
    p = client.get("/api/portfolio").json()
    assert p == {
        "cash_balance": 10000.0,
        "positions_value": 0.0,
        "total_value": 10000.0,
        "unrealized_pnl": 0.0,
        "positions": [],
    }
    # startup snapshot
    assert len(client.get("/api/portfolio/history").json()["snapshots"]) == 1


def test_buy_and_sell(client):
    r = client.post("/api/portfolio/trade", json={"ticker": "AAPL", "quantity": 2, "side": "buy"})
    assert r.status_code == 200
    body = r.json()
    assert body["trade"]["side"] == "buy" and body["trade"]["executed_at"].endswith("Z")
    assert body["portfolio"]["positions"][0]["ticker"] == "AAPL"
    assert body["portfolio"]["cash_balance"] < 10000.0
    assert len(client.get("/api/portfolio/history").json()["snapshots"]) == 2

    r = client.post("/api/portfolio/trade", json={"ticker": "AAPL", "quantity": 2, "side": "sell"})
    assert r.status_code == 200 and r.json()["portfolio"]["positions"] == []


def test_trade_errors(client):
    def err(**body):
        r = client.post("/api/portfolio/trade", json=body)
        assert r.status_code == 400
        return r.json()["error"]["code"]

    assert err(ticker="AAPL", quantity=1, side="short") == "invalid_side"
    assert err(ticker="AAPL", quantity=0, side="buy") == "invalid_quantity"
    assert err(ticker="AAPL", quantity=1_000_000, side="buy") == "insufficient_cash"
    assert err(ticker="AAPL", quantity=1, side="sell") == "insufficient_shares"
    assert err(ticker="ZZZZ", quantity=1, side="buy") == "no_price"


def test_unknown_api_route_uses_error_shape(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_held_ticker_stays_tracked_after_watchlist_removal(client):
    client.post("/api/portfolio/trade", json={"ticker": "NFLX", "quantity": 1, "side": "buy"})
    assert client.delete("/api/watchlist/NFLX").status_code == 204
    pos = client.get("/api/portfolio").json()["positions"][0]
    assert pos["ticker"] == "NFLX"
    # still priced, so it can be sold
    r = client.post("/api/portfolio/trade", json={"ticker": "NFLX", "quantity": 1, "side": "sell"})
    assert r.status_code == 200


def test_prices_carry_on_after_restart(settings):
    from fastapi.testclient import TestClient

    with TestClient(create_app(settings, static_dir=None)) as c:
        tickers = {t["ticker"] for t in c.get("/api/watchlist").json()["tickers"]}
    db = Database(settings.database_file)
    assert load_last_prices(db).keys() == tickers  # written on shutdown

    with db.connect() as conn:  # a price far from AAPL's ~$190 seed
        conn.execute("UPDATE last_prices SET price = 500.0 WHERE ticker = 'AAPL'")
    with TestClient(create_app(settings, static_dir=None)) as c:
        aapl = c.get("/api/watchlist").json()["tickers"][0]
    assert aapl["ticker"] == "AAPL"
    assert abs(aapl["price"] - 500.0) < 25  # carried on (a few ticks may have moved it)


def test_static_frontend_served(settings, tmp_path):
    from fastapi.testclient import TestClient

    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<h1>FinAlly</h1>")
    with TestClient(create_app(settings, static_dir=static)) as c:
        assert "FinAlly" in c.get("/").text
        assert c.get("/api/health").status_code == 200
