"""ACC-15 keeps a quick choice between written questions for prefetching."""

from heloyu.modules.questions.catalogue import QUESTIONS


def test_written_prompts_alternate_with_quick_choices() -> None:
    assert [q.kind for q in QUESTIONS] == ["text", "choice", "text", "multi", "text", "choice"]
