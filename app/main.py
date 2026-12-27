"""FastAPI application entry point: `uvicorn app.main:app`."""

from fastapi import APIRouter, Depends, FastAPI
from starlette.routing import Route, WebSocketRoute

from app.auth import BearerTokenGuard, require_token
from app.config import get_settings
from app.mcp_server import create_mcp_app
from app.routers import health


def create_app() -> FastAPI:
    """Build the application, failing loudly if required settings are missing."""
    # Read settings before anything is served: an unset PRENGINE_TOKEN must crash
    # the process at boot, never leave routes open.
    get_settings()

    mcp_app = create_mcp_app()

    app = FastAPI(
        title="PR Engine",
        version="0.1.0",
        lifespan=mcp_app.lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    # Open routes.
    app.include_router(health.router)

    # Everything under /api requires the bearer token.
    api = APIRouter(prefix="/api", dependencies=[Depends(require_token)])
    api.include_router(health.api_router)
    app.include_router(api)

    guarded_mcp = BearerTokenGuard(mcp_app)
    for path in ("/mcp", "/mcp/"):
        app.router.routes.append(Route(path, guarded_mcp))
        app.router.routes.append(WebSocketRoute(path, guarded_mcp))

    return app


app = create_app()
