"""SphereEMR Authentication Service — FastAPI application."""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from sphere_auth.config import auth_settings

_PACKAGE_DIR = Path(__file__).parent
_STATIC_DIR = _PACKAGE_DIR / "static"

app = FastAPI(title="SphereEMR Auth Service", version="0.1.0")

# Mount static files
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

# Import and include routers (after app is created to avoid circular imports)
from sphere_auth.routes.api import router as api_router  # noqa: E402
from sphere_auth.routes.auth import router as auth_router  # noqa: E402
from sphere_auth.routes.pages import router as pages_router  # noqa: E402

app.include_router(auth_router)
app.include_router(pages_router)
app.include_router(api_router)


@app.get("/health")
async def health_check() -> JSONResponse:
    """Health check endpoint."""
    return JSONResponse(
        content={"status": "healthy", "service": "sphere-auth"},
        status_code=200,
    )


def main() -> None:
    """Entry point for the sphere-auth CLI command."""
    import uvicorn

    logging.basicConfig(level=getattr(logging, auth_settings.log_level.upper(), logging.INFO))

    uvicorn.run(
        "sphere_auth.app:app",
        host=auth_settings.auth_host,
        port=auth_settings.auth_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
