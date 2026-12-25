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
        data.variant = 0
        assert (await choose(data, None)) == (c.bank[goal][0], "bank", [])
        for i in range(3):
            data.variant = i
            first, source, starters = await choose(data, Fake())
            assert source == "ai"
            assert len(set(starters)) == 3
            assert c.topics["music"] in first
            data.previous = {"about_you": c.topics["food"]}
            other, source, _ = await choose(data, Fake())
            assert source == "ai"
            assert other != first
            assert c.topics["food"] in other
            data.previous = {}
        data.easier = True
        assert (await choose(data, Fake()))[:2] == (c.easy[goal], "ai")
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
            return Generated(
                starters=(await super().write(data)).starters,
                question="What is your favourite story?" if bad == "moderation" else bad,
            )

        async def allowed(self, text: str) -> bool:
            return bad != "moderation"

    assert await choose(example(), Broken(), 0.01) == await choose(example(), None)


def test_new_language_requires_own_content(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unsupported"):
        content("xx")
    with pytest.raises(FileNotFoundError):
        content("xx", ("xx",), tmp_path)
    sample = content("en")
    sample.bank["about_you"] = ["Test locale?"]
    (tmp_path / "xx.json").write_text(sample.model_dump_json())
    assert content("xx", ("xx",), tmp_path).bank["about_you"] == ["Test locale?"]


@pytest.mark.parametrize("locale", ["en", "ar"])
async def test_every_approved_fallback_matches_the_reviewed_table(locale: str) -> None:
    document = Path(__file__).parents[4] / "docs/personality-questions-draft.md"
    sections = (await asyncio.to_thread(document.read_text)).split("\n## ")[1:]
    bank = content(locale).bank
    assert set(bank) == set(TEXT_QUESTIONS)
    for goal, section in zip(TEXT_QUESTIONS, sections, strict=True):
        rows = [line for line in section.splitlines() if line.startswith("|")][2:]
        expected = [line.split("|")[1 if locale == "en" else 2].strip() for line in rows]
        assert len(set(expected)) == 8
        assert bank[goal] == expected
        if goal == "about_you" and locale == "ar":
            assert expected[2] == "متى تشعر بالراحة في الحديث؟"
        data = example()
        data.locale, data.goal = locale, goal
        for index, wording in enumerate(expected):
            data.variant = index
            assert await choose(data, None) == (wording, "bank", [])


@pytest.mark.parametrize("locale", ["en", "ar"])
@pytest.mark.parametrize("failure", ["slow", "down", "unsafe", "moderation"])
async def test_bank_survives_provider_failure_for_each_goal(locale: str, failure: str) -> None:
    class Unavailable(Fake):
        async def write(self, data: Context) -> Generated:
            if failure == "slow":
                await asyncio.sleep(1)
            if failure == "down":
                raise OSError
            if failure == "unsafe":
                return Generated(
                    starters=(await super().write(data)).starters, question="https://example.com?"
                )
            return await super().write(data)

        async def allowed(self, text: str) -> bool:
            return False

    data = example()
    data.locale = locale
    for goal in TEXT_QUESTIONS:
        data.goal = goal
        assert await choose(data, Unavailable(), 0.01) == (content(locale).bank[goal][0], "bank", [])


@pytest.mark.parametrize(
    "bad",
    [
        "wrong?…",
        "صح…",
        "phone number…",
        "a@example.org…",
        "health…",
        "Done.",
        "I remember…",
        "a" * 65 + "…",
        "moderated…",
        "",
    ],
)
async def test_bad_starter_replaces_whole_bundle(bad: str) -> None:
    class Broken(Fake):
        async def write(self, data: Context) -> Generated:
            return Generated(question="Which memory?", starters=["I remember…", "It started with…", bad])

        async def allowed(self, text: str) -> bool:
            return "moderated" not in text

    assert await choose(example(), Broken()) == await choose(example(), None)
