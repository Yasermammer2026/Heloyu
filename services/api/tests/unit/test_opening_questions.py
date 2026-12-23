"""The curated opening questions (4.6): written by people, the same in the API image as in `content/`."""

import json
import uuid
from pathlib import Path

import pytest

from heloyu.modules.rooms import service

pytestmark = pytest.mark.covers("introductions")

REPO = Path(__file__).resolve().parents[4]


def test_the_packaged_copy_matches_the_curated_content() -> None:
    curated = (REPO / "content" / "opening-questions.json").read_text(encoding="utf-8")
    assert service.CONTENT.read_text(encoding="utf-8") == curated


def test_every_question_has_a_unique_id_english_and_arabic() -> None:
    questions = service.opening_questions()
    assert len(questions) >= 12
    assert len({question["id"] for question in questions}) == len(questions)
    for question in questions:
        assert question["en"].strip()[-1] in "?."  # a question, or an invitation ("Tell me about...")
        assert question["ar"].strip()[-1] in "؟."
        assert question["en"].strip()[-1] == {"؟": "?", ".": "."}[question["ar"].strip()[-1]]
        assert any("\u0600" <= char <= "\u06ff" for char in question["ar"])
        assert len(question["en"]) <= 90


def test_a_room_always_gets_the_same_question_in_each_language() -> None:
    room_id = uuid.uuid4()
    english, arabic = service.opening_question(room_id, "en"), service.opening_question(room_id, "ar")
    assert english == service.opening_question(room_id, "en")
    assert english.id == arabic.id
    assert english.text != arabic.text
    assert service.opening_question(room_id, "fr").text == english.text  # anything else reads English
    chosen = {service.opening_question(uuid.uuid4(), "en").id for _ in range(200)}
    assert len(chosen) > len(service.opening_questions()) // 2  # spread across the list


def test_the_file_is_valid_json_with_a_version() -> None:
    data = json.loads(service.CONTENT.read_text(encoding="utf-8"))
    assert data["version"] >= 1
