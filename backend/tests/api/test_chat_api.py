"""POST /api/chat in mock mode (LLM_MOCK=true, as in the E2E tests)."""


def test_chat_buy(client):
    r = client.post("/api/chat", json={"message": "buy 1 AAPL"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"id", "message", "actions", "created_at"}
    assert body["message"] == "Buying 1 AAPL."
    trade = body["actions"]["trades"][0]
    assert trade["status"] == "executed" and trade["ticker"] == "AAPL"
    assert client.get("/api/portfolio").json()["positions"][0]["ticker"] == "AAPL"


def test_chat_add_then_trade_new_ticker(client):
    assert client.post("/api/chat", json={"message": "add PYPL"}).json()["actions"][
        "watchlist_changes"
    ] == [{"ticker": "PYPL", "action": "add", "status": "applied"}]
    r = client.post("/api/chat", json={"message": "buy 1 PYPL"}).json()
    assert r["actions"]["trades"][0]["status"] == "executed"


def test_chat_failed_trade_warns(client):
    r = client.post("/api/chat", json={"message": "sell 5 AAPL"}).json()
    assert r["actions"]["trades"][0]["error"] == "insufficient_shares"
    assert "⚠ AAPL sell failed" in r["message"]


def test_chat_fail_returns_502(client):
    r = client.post("/api/chat", json={"message": "fail"})
    assert r.status_code == 502 and r.json()["error"]["code"] == "llm_error"


def test_chat_empty_message_is_invalid(client):
    r = client.post("/api/chat", json={"message": ""})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_request"


def test_chat_without_key_returns_502(settings):
    from fastapi.testclient import TestClient

    from app.main import create_app

    settings.llm_mock = False
    settings.openrouter_api_key = ""
    with TestClient(create_app(settings, static_dir=None)) as c:
        r = c.post("/api/chat", json={"message": "hi"})
    assert r.status_code == 502
    assert r.json()["error"]["message"] == "OPENROUTER_API_KEY not set"
