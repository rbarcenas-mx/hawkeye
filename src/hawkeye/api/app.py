from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from hawkeye.adapters.sql.database import engine
from hawkeye.adapters.sql.models import Base


def create_app() -> FastAPI:
    Base.metadata.create_all(bind=engine)

    app = FastAPI(
        title="HawkEye",
        description="Personal price tracker for e-commerce platforms",
        version="0.1.0",
    )

    templates = Jinja2Templates(directory="src/hawkeye/api/templates")
    app.state.templates = templates

    try:
        app.mount("/static", StaticFiles(directory="src/hawkeye/api/static"), name="static")
    except RuntimeError:
        # Static directory may not exist during early setup; OK to skip.
        pass

    return app
