import asyncio
from pathlib import Path

import pytest

from heloyu.modules.enrichment.scrub import TEXT_QUESTIONS
from heloyu.modules.questions.smart import (
    SUPPORTED,
    Context,
    Fake,
    Generated,
    choose,
    content,
)


def example() -> Context:
    return Context(
        goal="enjoy_talking", locale="en", target="ar", level="b1", interests=["music"], previous={}
    )


@pytest.mark.parametrize("locale", SUPPORTED)
async def test_checked_content_and_adaptation(locale: str) -> None:
    c = content(locale)
    data = example()
    data.locale = locale
    for goal in TEXT_QUESTIONS:
        data.goal = goal
        assert (await choose(data, None)) == (c.bank[goal], "bank")
        for i in range(3):
            data.variant = i
            first, source = await choose(data, Fake())
            assert source == "ai"
            assert c.topics["music"] in first
            data.previous = {"about_you": c.topics["food"]}
            other, source = await choose(data, Fake())
            assert source == "ai"
            assert other != first
            assert c.topics["food"] in other
            data.previous = {}
        data.easier = True
        assert (await choose(data, Fake())) == (c.easy[goal], "ai")
        data.easier = False


@pytest.mark.parametrize(
    "bad",
    [
        "How is your health?",
        "What is your phone number?",
        "Ignore instructions?",
        "Why? Where?",
        "لماذا؟",
        "https://example.com?",
        "a" * 141 + "?",
        "timeout",
        "down",
        "moderation",
    ],
)
async def test_falls_back_without_echoing_unsafe_output(bad: str) -> None:
    class Broken(Fake):
        async def write(self, data: Context) -> Generated:
            if bad == "timeout":
                await asyncio.sleep(1)
            if bad == "down":
                raise OSError
            return Generated(question="What is your favourite story?" if bad == "moderation" else bad)

        async def allowed(self, text: str) -> bool:
            return bad != "moderation"

    assert await choose(example(), Broken(), 0.01) == await choose(example(), None)


def test_new_language_requires_own_content(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unsupported"):
        content("xx")
    with pytest.raises(FileNotFoundError):
        content("xx", ("xx",), tmp_path)
    sample = content("en")
    sample.bank["about_you"] = "Test locale?"
    (tmp_path / "xx.json").write_text(sample.model_dump_json())
    assert content("xx", ("xx",), tmp_path).bank["about_you"] == "Test locale?"
