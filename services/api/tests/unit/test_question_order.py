"""Style and reasons supply context before any AI prompt."""

from heloyu.modules.questions.catalogue import QUESTIONS


def test_context_precedes_written_prompts() -> None:
    assert [q.kind for q in QUESTIONS] == ["choice", "multi", "text", "text", "text", "choice"]
    assert [q.code for q in QUESTIONS] == [
        "talk_style",
        "motivation",
        "about_you",
        "enjoy_talking",
        "partner_qualities",
        "frequency",
    ]
