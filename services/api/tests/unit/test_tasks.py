from heloyu.infrastructure.celery_app import celery_app
from heloyu.modules.health.tasks import heartbeat, ping


def test_ping_task_returns_pong() -> None:
    assert ping.apply().get() == "pong"


def test_heartbeat_is_scheduled_by_beat() -> None:
    schedule = celery_app.conf.beat_schedule
    assert schedule["system-heartbeat"]["task"] == "system.heartbeat"
    assert heartbeat.apply().get()


def test_worker_entry_point_exposes_the_configured_app() -> None:
    """`celery -A heloyu.worker` (worker and beat containers) must find the app with its tasks."""
    from heloyu import worker

    assert worker.app is celery_app
    assert {"system.ping", "system.heartbeat"} <= set(worker.app.tasks)
