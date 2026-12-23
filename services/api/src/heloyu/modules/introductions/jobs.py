"""Asking for a matching pass now, instead of waiting for the next beat (at most a minute)."""

import logging

logger = logging.getLogger(__name__)

TASK = "introductions.match"
# A pass asked for now is worth nothing a minute later: the beat has run one by then.
EXPIRES_SECONDS = 60


def enqueue_pass() -> None:
    """After commit only. If the broker is down nothing is lost: the beat runs a pass every minute."""
    from heloyu.infrastructure.celery_app import celery_app

    try:
        celery_app.send_task(TASK, ignore_result=True, retry=False, expires=EXPIRES_SECONDS)
    except Exception:
        logger.warning("matching pass enqueue failed; the beat will run one")
