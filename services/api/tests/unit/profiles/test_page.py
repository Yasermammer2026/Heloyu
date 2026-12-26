import pytest

from heloyu.modules.profiles.models import ProfilePage
from heloyu.modules.profiles.page import Draft, Section, checked, fake, valid, visible


@pytest.mark.parametrize(
    "line",
    [
        "My salary is high",
        "example@example.org",
        "Call me on 12345678",
        "I vote for them",
        "كيف حالك؟",
        "a" * 61,
        "https://a.org",
        "",
    ],
)
def test_rejects_bad_sections_independently(line: str) -> None:
    facts = ["I like cooking"]
    result = Draft(
        sections=[
            Section(language="en", section="headline", text=line, evidence=facts[0]),
            Section(language="en", section="style", text="I sing", evidence="I like singing"),
            Section(language="en", section="partner", text="I like cooking", evidence=facts[0]),
        ]
    )
    assert checked(result, facts) == {"en": {"partner": facts[0]}, "ar": {}}


def test_limits_and_translations() -> None:
    assert valid("about", "word " * 60, "en")
    assert not valid("about", "word " * 59, "en")
    assert not valid("about", "word " * 101, "en")
    assert valid("topics", "Books\nFilms\nMusic", "en")
    assert not valid("topics", "Books\nFilms", "en")
    assert not valid("ask", "Questions?", "en")
    facts = ["I like films"]
    for locale, sections in checked(fake(facts, False), facts).items():
        assert set(sections) == {"headline", "ask"}
        assert valid("ask", sections["ask"], locale)
    assert fake([], False).sections == []
    assert fake(facts, False) != fake(facts, True)


def test_the_viewer_projection_has_no_path_to_drafts() -> None:
    row = ProfilePage(
        draft={"headline": "never"},
        published={"headline": "approved", "style": "private", "ask": "close"},
        tiers={"headline": "matches", "style": "hidden", "ask": "close"},
    )
    assert visible(row, "none") == {}
    assert visible(row, "match") == {"headline": "approved"}
    assert visible(row, "close") == {"headline": "approved", "ask": "close"}


@pytest.mark.parametrize(
    "facts",
    [
        [
            "I listen first and ask questions when comfortable",
            "I like cooking family recipes old films and books of short stories",
            "A patient partner who corrects me gently",
            "I want to speak with my family",
        ],
        [
            "أستمع أولًا ثم أسأل عندما أشعر بالراحة",
            "أحب الطبخ ووصفات العائلة والأفلام القديمة والكتب والقصص القصيرة",
            "شريك صبور يصحح لي بلطف",
            "أريد أن أتحدث مع عائلتي",
        ],
    ],
)
def test_bilingual_review_pages(facts: list[str]) -> None:
    from heloyu.modules.profiles.page import LIMITS

    for sections in checked(fake(facts, False), facts).values():
        assert set(sections) == set(LIMITS)
    assert not checked(fake(["My grandmother cooks"], False), ["My grandmother cooks"])["en"]
