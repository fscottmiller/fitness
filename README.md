# PR Engine

A single-athlete training API: FastAPI + SQLite, with an MCP server for the
planning client.

## Requirements

- Python 3.12 (pinned in `.python-version`)
- [uv](https://docs.astral.sh/uv/)

## Setup

```bash
uv sync
cp .env.example .env   # then set PRENGINE_TOKEN
```

`PRENGINE_TOKEN` must be at least 32 characters (ignoring surrounding
whitespace); otherwise the app refuses to start. Generate one with
`python -c 'import secrets; print(secrets.token_urlsafe(32))'`.

## Run

```bash
uv run uvicorn app.main:app --reload
```

- `GET /health` — open, returns `{"status":"ok"}`
- `GET /api/*` — requires `Authorization: Bearer $PRENGINE_TOKEN`
- `/mcp` — MCP server (FastMCP 3.x, streamable HTTP), same bearer token. No
  tools are registered yet

The OpenAPI schema and interactive API documentation routes are disabled.

## Tests

```bash
uv run pytest
```

## Migrations

Alembic is initialized with no migrations yet (tables land in #1).

```bash
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "..."
```
