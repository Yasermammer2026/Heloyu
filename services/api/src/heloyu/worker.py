"""Celery entry point shared by the worker and beat: `celery -A heloyu.worker ...`."""

from heloyu.core.config import get_settings
from heloyu.core.logging import configure_logging
from heloyu.infrastructure.celery_app import celery_app

configure_logging(get_settings().log_level)

app = celery_app
