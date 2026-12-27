"""Tests for app/config.py."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import get_settings
from app.main import create_app


def test_boot_fails_when_token_unset(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """An unset PRENGINE_TOKEN crashes at startup, never authenticates everyone."""
    monkeypatch.delenv("PRENGINE_TOKEN", raising=False)
    # Run from an empty directory so a developer's .env can't supply the token.
    monkeypatch.chdir(tmp_path)

    with pytest.raises(ValidationError):
        create_app()


@pytest.mark.parametrize(
    "token",
    ["change-me", " change-me ", "", " \t", "x" * 31, f" {'x' * 31}\t", " " * 40],
)
def test_boot_fails_when_token_is_short_or_blank(
    monkeypatch: pytest.MonkeyPatch, token: str
) -> None:
    """Placeholder, blank, and under-32-character tokens all refuse to boot."""
    monkeypatch.setenv("PRENGINE_TOKEN", token)

    with pytest.raises(ValidationError, match="PRENGINE_TOKEN must be at least 32"):
        create_app()


def test_boot_accepts_32_character_token(monkeypatch: pytest.MonkeyPatch) -> None:
    token = "x" * 32
    monkeypatch.setenv("PRENGINE_TOKEN", token)

    create_app()

    assert get_settings().prengine_token == token
