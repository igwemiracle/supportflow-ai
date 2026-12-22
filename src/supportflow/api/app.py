from fastapi import FastAPI

from supportflow.api.routes import health


def create_app() -> FastAPI:
    app = FastAPI(
        title="SupportFlow AI",
        version="0.1.0",
        description="AI-powered customer support platform: ticket API.",
    )
    app.include_router(health.router)
    return app