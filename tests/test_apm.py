"""Fresh-process startup checks for the optional New Relic agent."""

import os
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

_OFFLINE = """
import sys

network_calls = []

def block_network(event, args):
    if event in {
        "socket.connect", "socket.sendto", "socket.getaddrinfo",
        "socket.gethostbyname", "socket.gethostbyname_ex", "socket.getnameinfo",
    }:
        network_calls.append(event)
        raise AssertionError(event)

sys.addaudithook(block_network)
"""


def run_startup(code: str, **new_relic_env: str) -> None:
    env = {
        key: value for key, value in os.environ.items() if not key.startswith("NEW_RELIC_")
    }
    result = subprocess.run(
        [sys.executable, "-c", dedent(_OFFLINE) + dedent(code) + "\nassert not network_calls"],
        cwd=Path(__file__).resolve().parents[1],
        env=env | new_relic_env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("license_key", [None, "", " \t"])
def test_startup_without_license_does_not_load_apm(license_key: str | None) -> None:
    env = {"NEW_RELIC_LICENSE_KEY": license_key} if license_key is not None else {}
    run_startup(
        """
        from fastapi.testclient import TestClient
        from app.main import app

        with TestClient(app) as client:
            assert client.get("/health").json() == {"status": "ok"}
            assert client.post("/mcp").status_code == 401
        assert not any(name == "newrelic" or name.startswith("newrelic.") for name in sys.modules)
        """,
        **env,
    )


@pytest.mark.parametrize("app_name", [None, "fitness-test"])
def test_startup_with_license_loads_low_volume_apm(app_name: str | None) -> None:
    env = {
        "NEW_RELIC_LICENSE_KEY": "offline-test-key",
        "NEW_RELIC_INFINITE_TRACING_TRACE_OBSERVER_HOST": "disabled.invalid",
    }
    if app_name is not None:
        env["NEW_RELIC_APP_NAME"] = app_name
    run_startup(
        f"""
        from unittest.mock import patch
        from newrelic import agent
        from newrelic.core.attribute_filter import AttributeFilter, DST_ALL, DST_NONE
        from newrelic.core.config import global_settings_dump

        with patch.object(agent, "initialize", wraps=agent.initialize) as initialize:
            from app.main import app

        initialize.assert_called_once()
        settings = agent.global_settings()
        assert settings.enabled
        assert settings.app_name == {app_name or "fitness"!r}
        assert settings.license_key == "offline-test-key"
        assert not settings.application_logging.forwarding.enabled
        assert not settings.infinite_tracing.enabled
        assert settings.distributed_tracing.enabled
        limits = settings.event_harvest_config.harvest_limits
        assert (limits.analytic_event_data, limits.span_event_data, limits.custom_event_data) == (200, 200, 100)
        assert settings.transaction_tracer.record_sql == "obfuscated"
        assert settings.capture_params is False
        assert settings.strip_exception_messages.enabled
        assert not settings.error_collector.capture_source
        attribute_filter = AttributeFilter(global_settings_dump())
        for attribute in (
            "request.headers.authorization", "request.headers.cookie", "request.parameters.token",
            "request.body", "request.uri", "response.headers.setCookie",
        ):
            assert attribute_filter.apply(attribute, DST_ALL) == DST_NONE, attribute

        from starlette.applications import Starlette
        assert hasattr(Starlette.__call__, "__wrapped__")
        """,
        **env,
    )
