from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from heloyu import __version__
from heloyu.core.config import get_settings
from heloyu.core.errors import RequestIdMiddleware, install_error_handlers
from heloyu.core.logging import configure_logging
from heloyu.modules.accounts.router import router as accounts_router
from heloyu.modules.admin.router import router as admin_router
from heloyu.modules.auth.router import router as auth_router
from heloyu.modules.enrichment.router import router as enrichment_router
from heloyu.modules.health.router import router as health_router
from heloyu.modules.introductions.router import router as introductions_router
from heloyu.modules.languages.router import router as languages_router
from heloyu.modules.media.router import router as media_router
from heloyu.modules.privacy.router import router as privacy_router
from heloyu.modules.profiles.router import router as profiles_router
from heloyu.modules.questions.router import router as questions_router
from heloyu.modules.rooms.router import router as rooms_router
from heloyu.modules.safety.fictional import router as fictional_router
from heloyu.modules.safety.router import router as safety_router
from heloyu.modules.staff.router import router as staff_router
from heloyu.modules.test_people import service as _test_people  # noqa: F401  registers the matching hook
from heloyu.modules.universities.router import router as universities_router


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="Heloyu API", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    app.add_middleware(RequestIdMiddleware)
    install_error_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(accounts_router)
    app.include_router(languages_router)
    app.include_router(profiles_router)
    app.include_router(questions_router)
    app.include_router(enrichment_router)
    app.include_router(media_router)
    app.include_router(universities_router)
    app.include_router(safety_router)
    app.include_router(privacy_router)
    app.include_router(introductions_router)
    app.include_router(rooms_router)
    app.include_router(staff_router)
    app.include_router(admin_router)
    if not settings.is_production:  # development and test only; the route also checks again per request
        app.include_router(fictional_router)
    return app


app = create_app()
