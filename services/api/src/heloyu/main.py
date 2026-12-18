from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from heloyu import __version__
from heloyu.core.config import get_settings
from heloyu.core.logging import configure_logging
from heloyu.modules.health.router import router as health_router


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="Heloyu API", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router)
    return app


app = create_app()
