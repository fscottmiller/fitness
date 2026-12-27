"""Bearer token authentication for every non-public route."""

import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import Settings, get_settings

UNAUTHORIZED_DETAIL = "Missing or invalid bearer token"
UNAUTHORIZED_HEADERS = {"WWW-Authenticate": "Bearer"}

# auto_error=False so a missing header lands on our 401 below rather than
# FastAPI's built-in 403 for absent credentials.
bearer_scheme = HTTPBearer(auto_error=False)


def token_is_valid(
    credentials: HTTPAuthorizationCredentials | None, settings: Settings
) -> bool:
    """Return whether `credentials` carry the configured bearer token.

    The single comparison both the route dependency and the ASGI guard go
    through, so /api and /mcp cannot drift apart.
    """
    if credentials is None:
        return False
    # Bytes, not str: compare_digest raises TypeError on non-ASCII str, which
    # would turn a bad token into a 500 instead of a 401.
    return secrets.compare_digest(
        credentials.credentials.encode(), settings.prengine_token.encode()
    )


def require_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Reject the request unless it carries the configured bearer token."""
    if not token_is_valid(credentials, settings):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=UNAUTHORIZED_DETAIL,
            headers=UNAUTHORIZED_HEADERS,
        )


class BearerTokenGuard:
    """ASGI middleware applying the same bearer check to a sub-app.

    ASGI sub-apps never see FastAPI's dependency system, so `/mcp` needs the
    check at the transport level to be guarded at all.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        credentials = await bearer_scheme(HTTPConnection(scope))
        if not token_is_valid(credentials, get_settings()):
            response = JSONResponse(
                {"detail": UNAUTHORIZED_DETAIL},
                status_code=status.HTTP_401_UNAUTHORIZED,
                headers=UNAUTHORIZED_HEADERS,
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
