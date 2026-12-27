"""Shared fixtures.

Deliberately thin: the full harness (temp-file DB per test, factories) lands with
the test-harness issue. What is here is what the skeleton's tests need.
"""

import os
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Set before app modules are imported: `app.main` builds the app at import time,
# and that read of Settings is the boot check under test elsewhere in this suite.
TEST_TOKEN = "test-token-" + "x" * 32
os.environ["PRENGINE_TOKEN"] = TEST_TOKEN

from app.config import get_settings
from app.main import create_app


@pytest.fixture(autouse=True)
def clear_settings_cache() -> Iterator[None]:
    """Clear the cached Settings around every test so env edits don't leak."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def app() -> Iterator[FastAPI]:
    """A fresh app per test, with its lifespan run.

    Startup matters here: the MCP session manager is created in the lifespan and
    refuses to run twice, so each test gets its own app rather than sharing the
    module-level one. Entering a throwaway TestClient is what drives that
    lifespan, leaving the clients below free of it — a test may build as many as
    it needs.
    """
    application = create_app()
    with TestClient(application):
        yield application


@pytest.fixture
def token() -> str:
    """The bearer token the test app is configured with."""
    return TEST_TOKEN


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    """Client with no credentials attached."""
    return TestClient(app)


@pytest.fixture
def auth_client(app: FastAPI) -> TestClient:
    """Client carrying a valid bearer token."""
    return TestClient(app, headers={"Authorization": f"Bearer {TEST_TOKEN}"})
