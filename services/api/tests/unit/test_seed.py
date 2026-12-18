from tests.support.seed import seeded_random, stable_uuid


def test_stable_uuid_is_deterministic_and_distinct() -> None:
    assert stable_uuid("user:alice") == stable_uuid("user:alice")
    assert stable_uuid("user:alice") != stable_uuid("user:bob")


def test_seeded_random_repeats() -> None:
    assert [seeded_random().random() for _ in range(2)] == [seeded_random().random()] * 2
