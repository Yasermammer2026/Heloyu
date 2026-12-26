"""Celery integration: a real in-process worker consumes tasks through the test Redis broker."""

from collections.abc import Iterator

import pytest
from celery.contrib.testing.worker import start_worker

from heloyu.infrastructure.celery_app import celery_app
from heloyu.modules.health.tasks import heartbeat, ping

pytestmark = [pytest.mark.integration, pytest.mark.covers("health"), pytest.mark.serial]


@pytest.fixture(scope="module")
def worker() -> Iterator[None]:
    # Other tests ask for matching passes through this isolated test broker; nobody consumes them there.
    # Start from an empty queue so this worker answers the ping, not a backlog.
    celery_app.control.purge()
    with start_worker(celery_app, pool="solo", perform_ping_check=False, loglevel="WARNING"):
        yield


@pytest.mark.usefixtures("worker")
def test_ping_round_trip_through_broker() -> None:
    assert ping.delay().get(timeout=15) == "pong"


@pytest.mark.usefixtures("worker")
def test_heartbeat_runs_on_worker() -> None:
    assert heartbeat.delay().get(timeout=15).startswith("20")
