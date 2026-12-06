"""Pytest configuration and fixtures."""

import pytest


@pytest.fixture
def event_loop_policy():
    """Use the default event loop policy for all async tests."""
    import asyncio

    return asyncio.DefaultEventLoopPolicy()


@pytest.fixture
def settings(tmp_path):
    """Isolated settings: temp database, simulator, mock LLM, no .env."""
    from app.config import Settings

    return Settings(
        _env_file=None,
        db_path=str(tmp_path / "test.db"),
        llm_mock=True,
        # Pin keys so real ones in the environment never reach tests.
        openrouter_api_key="",
        massive_api_key="",
    )


@pytest.fixture
def client(settings):
    """TestClient with the full lifespan (database + simulator) running."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(settings, static_dir=None)) as c:
        yield c


@pytest.fixture
def db(tmp_path):
    from app.db import Database

    database = Database(tmp_path / "svc.db")
    database.initialize()
    return database
