import logging
from datetime import UTC, datetime

from heloyu.infrastructure.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="system.ping")  # type: ignore[untyped-decorator]
def ping() -> str:
    """Round-trip check for the worker: returns "pong"."""
    return "pong"


@celery_app.task(name="system.heartbeat")  # type: ignore[untyped-decorator]
def heartbeat() -> str:
    """Scheduled by Celery Beat to prove the scheduler runs."""
    now = datetime.now(UTC).isoformat()
    logger.info("heartbeat %s", now)
    return now
