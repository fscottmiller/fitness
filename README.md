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

### New Relic APM (optional)

Set `NEW_RELIC_LICENSE_KEY` in the server's process environment to enable APM
for the API and its mounted MCP server. Optionally set `NEW_RELIC_APP_NAME` to
override the default name, `fitness`. Use the same Uvicorn command above. Keep
the license key in your deployment's secret store, not in the repository.
An unset or blank key leaves APM off without importing the agent.

APM disables log forwarding and Infinite Tracing. Distributed tracing uses
local harvest caps of 200 transaction events, 200 span events, and 100 custom
events. SQL is obfuscated, and request headers (including Authorization and
cookies), query parameters, and request bodies are not sent. The caps reduce
ingest per process; they are not an account-wide byte limit. Monitor total
New Relic ingest across deployments to stay below the shared free-tier limit.

## Database backups

```bash
uv run python scripts/backup_db.py prengine.db /path/to/backups/prengine-backup.db
```

Use your configured `DATABASE_PATH` as the source if it differs from
`prengine.db`. The script can back up a running database and only publishes
the backup after it passes SQLite's integrity check.
The destination directory must exist on a filesystem that supports hard
links and directory syncing. Neither the destination file nor any of its
SQLite sidecar files (`-journal`, `-wal`, `-shm`) may already exist.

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
