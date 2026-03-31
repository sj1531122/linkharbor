from pathlib import Path

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from linkharbor.config import Settings
from linkharbor.db import bootstrap_storage
from linkharbor.intake.routes import router as intake_router
from linkharbor.web.routes import router as web_router


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        bootstrap_storage(resolved_settings)
        yield

    app = FastAPI(title="LinkHarbor", lifespan=lifespan)
    app.state.settings = resolved_settings

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(intake_router)
    app.include_router(web_router)
    app.mount(
        "/static",
        StaticFiles(directory=str(Path(__file__).resolve().parent / "static")),
        name="static",
    )

    return app


app = create_app()
