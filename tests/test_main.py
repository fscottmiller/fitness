"""Tests for application-level routing."""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_schema_routes_are_disabled(
    client: TestClient, auth_client: TestClient, path: str
) -> None:
    assert client.get(path).status_code == 404
    assert auth_client.get(path).status_code == 404


@pytest.mark.parametrize("path", ["/does-not-exist", "/mcp/does-not-exist"])
def test_unknown_routes_are_not_guarded(client: TestClient, path: str) -> None:
    assert client.get(path, follow_redirects=False).status_code == 404
