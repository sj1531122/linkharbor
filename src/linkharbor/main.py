from fastapi import FastAPI


def create_app() -> FastAPI:
    app = FastAPI(title="LinkHarbor")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
