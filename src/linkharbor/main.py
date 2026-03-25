from contextlib import asynccontextmanager

from fastapi import FastAPI

from linkharbor.config import Settings
from linkharbor.db import bootstrap_storage
from linkharbor.intake.routes import router as intake_router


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

    return app


app = create_app()
