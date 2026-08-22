from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from hawkeye.adapters.sql.database import engine
from hawkeye.adapters.sql.models import Base
from hawkeye.api.routes import config as config_routes
from hawkeye.api.routes import dashboard as dashboard_routes
from hawkeye.api.routes import offers as offers_routes
from hawkeye.api.routes import products as products_routes
from hawkeye.api.routes import runs as runs_routes


def _safe_url(value: str | None) -> str:
    """Only allow http/https URLs; anything else becomes a safe '#'. Prevents javascript:/data: XSS."""
    if value and value.startswith(("http://", "https://")):
        return value
    return "#"


def create_app() -> FastAPI:
    Base.metadata.create_all(bind=engine)

    app = FastAPI(
        title="HawkEye",
        description="Personal price tracker for e-commerce platforms",
        version="0.1.0",
    )

    templates = Jinja2Templates(directory="src/hawkeye/api/templates")
    templates.env.filters["safe_url"] = _safe_url
    app.state.templates = templates

    try:
        app.mount("/static", StaticFiles(directory="src/hawkeye/api/static"), name="static")
    except RuntimeError:
        # Static directory may not exist during early setup; OK to skip.
        pass

    app.include_router(config_routes.router)
    app.include_router(config_routes.page_router)
    app.include_router(runs_routes.router)
    app.include_router(offers_routes.router)
    app.include_router(products_routes.router)
    app.include_router(dashboard_routes.router)

    return app
