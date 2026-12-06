"""Chat: mock rules, LLM call handling, execution and history."""

import json
from types import SimpleNamespace

import pytest

from app.config import Settings
from app.errors import AppError
from app.market import PriceCache
from app.market.simulator import SimulatorDataSource
from app.services import chat
from app.services.market import tracked_tickers


@pytest.mark.parametrize(
    ("msg", "text", "trades", "changes"),
    [
        ("buy 10 aapl", "Buying 10 AAPL.", [("AAPL", "buy", 10.0)], []),
        ("SELL 2.5 TSLA", "Selling 2.5 TSLA.", [("TSLA", "sell", 2.5)], []),
        ("add pypl", "Adding PYPL to your watchlist.", [], [("PYPL", "add")]),
        ("watch PYPL", "Adding PYPL to your watchlist.", [], [("PYPL", "add")]),
        ("Remove nflx", "Removing NFLX from your watchlist.", [], [("NFLX", "remove")]),
        ("how am I doing?", "Mock response: I received your message.", [], []),
    ],
)
def test_mock_rules(msg, text, trades, changes):
    r = chat.mock_response(msg)
    assert r.message == text
    assert [(t.ticker, t.side, t.quantity) for t in r.trades] == trades
    assert [(c.ticker, c.action) for c in r.watchlist_changes] == changes


def test_mock_fail():
    with pytest.raises(AppError) as exc:
        chat.mock_response(" FAIL ")
    assert exc.value.code == "llm_error"


def test_schema_has_every_property_required():
    schema = chat.LLMResponse.model_json_schema()
    assert set(schema["required"]) == {"message", "trades", "watchlist_changes"}
    for name in ("TradeAction", "WatchlistAction"):
        d = schema["$defs"][name]
        assert set(d["required"]) == set(d["properties"])


# --- call_llm with a stubbed litellm ---------------------------------------------

KEYED = Settings(_env_file=None, openrouter_api_key="k", llm_mock=False)
VALID = json.dumps({"message": "hi", "trades": [], "watchlist_changes": []})


def _stub(monkeypatch, *outputs):
    calls = []
    outputs = list(outputs)

    async def fake(**kwargs):
        calls.append(kwargs)
        out = outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=out))])

    monkeypatch.setattr(chat.litellm, "acompletion", fake)
    return calls


async def test_call_llm_passes_expected_arguments(monkeypatch):
    calls = _stub(monkeypatch, VALID)
    reply = await chat.call_llm([{"role": "user", "content": "x"}], KEYED)
    assert reply.message == "hi"
    kw = calls[0]
    assert kw["model"] == "openrouter/openai/gpt-oss-120b"
    assert kw["response_format"] is chat.LLMResponse
    assert kw["api_key"] == "k" and kw["timeout"] == 30
    assert kw["extra_body"] == {"provider": {"order": ["cerebras"]}}


async def test_call_llm_retries_invalid_output_once(monkeypatch):
    calls = _stub(monkeypatch, "not json", VALID)
    assert (await chat.call_llm([], KEYED)).message == "hi"
    assert len(calls) == 2


async def test_call_llm_two_invalid_outputs_fail(monkeypatch):
    _stub(monkeypatch, "{}", '{"message": "x"}')
    with pytest.raises(AppError) as exc:
        await chat.call_llm([], KEYED)
    assert exc.value.code == "llm_error"


async def test_call_llm_provider_error(monkeypatch):
    _stub(monkeypatch, TimeoutError("slow"))
    with pytest.raises(AppError) as exc:
        await chat.call_llm([], KEYED)
    assert exc.value.code == "llm_error"


async def test_call_llm_without_key():
    with pytest.raises(AppError) as exc:
        await chat.call_llm([], Settings(_env_file=None, openrouter_api_key=""))
    assert exc.value.message == "OPENROUTER_API_KEY not set"


# --- handle_chat -----------------------------------------------------------------


@pytest.fixture
async def env(db):
    cache = PriceCache()
    source = SimulatorDataSource(cache, update_interval=60)
    await source.start(tracked_tickers(db))
    yield db, cache, source
    await source.stop()


async def test_real_path_builds_prompt_with_context_and_history(env, monkeypatch):
    db, cache, source = env
    reply = json.dumps(
        {
            "message": "Bought.",
            "trades": [{"ticker": "aapl", "side": "buy", "quantity": 1}],
            "watchlist_changes": [{"ticker": "PYPL", "action": "add"}],
        }
    )
    calls = _stub(monkeypatch, reply, VALID)
    result = await chat.handle_chat("buy one apple", KEYED, db, cache, source)
    assert result["message"] == "Bought."
    assert result["actions"]["trades"][0]["status"] == "executed"
    assert result["actions"]["watchlist_changes"] == [
        {"ticker": "PYPL", "action": "add", "status": "applied"}
    ]

    await chat.handle_chat("and now?", KEYED, db, cache, source)
    msgs = calls[1]["messages"]
    assert msgs[0]["role"] == "system" and "FinAlly" in msgs[0]["content"]
    assert '"AAPL"' in msgs[0]["content"]  # portfolio context in the same message
    assert [m["role"] for m in msgs].count("system") == 1
    assert [m["content"] for m in msgs[1:]] == ["buy one apple", "Bought.", "and now?"]


async def test_failed_actions_are_reported_and_others_still_run(env, monkeypatch):
    db, cache, source = env
    reply = json.dumps(
        {
            "message": "Done.",
            "trades": [
                {"ticker": "TSLA", "side": "buy", "quantity": 500},
                {"ticker": "AAPL", "side": "buy", "quantity": 1},
            ],
            "watchlist_changes": [{"ticker": "AAPL", "action": "add"}],
        }
    )
    _stub(monkeypatch, reply)
    result = await chat.handle_chat("go", KEYED, db, cache, source)
    trades = result["actions"]["trades"]
    assert trades[0] == {
        "ticker": "TSLA",
        "side": "buy",
        "quantity": 500,
        "status": "failed",
        "error": "insufficient_cash",
    }
    assert trades[1]["status"] == "executed" and "price" in trades[1]
    assert result["actions"]["watchlist_changes"][0]["error"] == "already_exists"
    lines = result["message"].splitlines()
    assert lines[0] == "Done."
    assert lines[1].startswith("⚠ AAPL add failed")
    assert lines[2].startswith("⚠ TSLA buy failed: Need $")


async def test_llm_failure_stores_only_user_message(env, monkeypatch):
    db, cache, source = env
    _stub(monkeypatch, RuntimeError("down"))
    with pytest.raises(AppError):
        await chat.handle_chat("hello", KEYED, db, cache, source)
    with db.connect() as conn:
        rows = conn.execute("SELECT role, actions FROM chat_messages").fetchall()
    assert [(r["role"], r["actions"]) for r in rows] == [("user", None)]
