from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api import projects, reports
from app.config import Settings
from app.database import Db, make_session_factory
from app.schemas import HealthResponse


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    factory = make_session_factory(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        factory.kw["bind"].dispose()

    app = FastAPI(title="Social AI — NGO Reporting API", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.session_factory = factory
    app.include_router(projects.router, prefix="/api/v1")
    app.include_router(reports.router, prefix="/api/v1")

    @app.get("/health", response_model=HealthResponse, tags=["Service"])
    def health(session: Db):
        session.execute(text("SELECT 1"))
        return {"status": "ok"}

    return app
