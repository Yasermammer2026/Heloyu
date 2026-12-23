from celery import Celery

from heloyu.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "heloyu",
    broker=str(settings.celery_broker_url),
    backend=str(settings.celery_result_backend),
    include=[
        "heloyu.modules.health.tasks",
        "heloyu.modules.privacy.tasks",
        "heloyu.modules.enrichment.tasks",
        "heloyu.modules.introductions.tasks",
    ],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=3600,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "system-heartbeat": {"task": "system.heartbeat", "schedule": 300.0},
        "privacy-sweep": {"task": "privacy.sweep", "schedule": 3600.0},
        "enrichment-sweep": {"task": "enrichment.sweep", "schedule": 300.0},
        "introductions-match": {"task": "introductions.match", "schedule": 60.0},
        "introductions-notify": {"task": "introductions.notify", "schedule": 60.0},
    },
)
