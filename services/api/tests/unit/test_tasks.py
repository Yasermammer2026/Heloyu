import pytest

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


def test_enrichment_tasks_are_registered_and_swept_by_beat() -> None:
    from heloyu.modules.enrichment import tasks  # noqa: F401 - registers the tasks

    assert {"enrichment.enrich", "enrichment.sweep"} <= set(celery_app.tasks)
    sweep = celery_app.conf.beat_schedule["enrichment-sweep"]
    assert sweep["task"] == "enrichment.sweep"
    assert sweep["schedule"] <= 600  # a lost enqueue waits minutes, not hours


def test_a_broker_failure_on_enqueue_is_left_to_the_sweep(monkeypatch: pytest.MonkeyPatch) -> None:
    import uuid

    from heloyu.modules.enrichment import jobs

    def down(*args: object, **kwargs: object) -> None:
        raise ConnectionError("broker down")

    monkeypatch.setattr(celery_app, "send_task", down)
    jobs.enqueue(uuid.uuid4())  # no exception: the row is already pending and durable
    sent: list[tuple[object, ...]] = []
    monkeypatch.setattr(celery_app, "send_task", lambda *args, **kwargs: sent.append((args, kwargs)))
    user = uuid.uuid4()
    jobs.enqueue(user)
    assert sent == [(("enrichment.enrich",), {"args": [str(user)], "ignore_result": True, "retry": False})]


def test_asking_to_be_introduced_asks_for_a_pass_now_and_a_broker_failure_waits_for_the_beat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from heloyu.modules.introductions import jobs

    def down(*args: object, **kwargs: object) -> None:
        raise ConnectionError("broker down")

    monkeypatch.setattr(celery_app, "send_task", down)
    jobs.enqueue_pass()  # no exception: the beat runs a pass every minute anyway
    sent: list[tuple[object, ...]] = []
    monkeypatch.setattr(celery_app, "send_task", lambda *args, **kwargs: sent.append((args, kwargs)))
    jobs.enqueue_pass()
    assert sent == [(("introductions.match",), {"ignore_result": True, "retry": False, "expires": 60})]
    assert celery_app.conf.beat_schedule["introductions-match"]["schedule"] <= 60
