"""Enqueueing, kept apart from the task module so the API never imports the worker's code paths."""

import logging
import uuid

logger = logging.getLogger(__name__)

TASK = "enrichment.enrich"


def enqueue(user_id: uuid.UUID) -> None:
    """After commit only. If the broker is down the row stays pending and the beat sweep enqueues it."""
    from heloyu.infrastructure.celery_app import celery_app

    try:
        celery_app.send_task(TASK, args=[str(user_id)], ignore_result=True, retry=False)
    except Exception:
        logger.warning("enrichment enqueue failed; the sweep will pick it up")
