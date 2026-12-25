"""Bilingual content boundaries and external request contracts."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import openai
import pytest

from heloyu.core.config import Settings
from heloyu.modules.profiles import page
from heloyu.modules.questions import smart


@pytest.mark.parametrize(
    "text",
    [
        "أحب التمشي في المدينة",
        "أحب جمال الطبيعة",
        "أحب الحديث عن شمال البلاد",
        "أحب مشاهدة Netflix",
        "أتعلم العربية منذ 3 سنوات",
        "I like playing the saxophone",
        "Do you enjoy telling a story or asking questions first?",
        "I love music from the 90s",
        "Cooking: maqluba, bread",
        "I love Beyoncé and café culture",
        "I cook 2/3 days",
    ],
)
def test_owner_words(text: str) -> None:
    assert page.valid("style", text, "ar" if text.startswith("أ") else "en")


@pytest.mark.parametrize(
    "text",
    [
        "الدين والسياسة",
        "وبصحتي",
        "براتبي",
        "religious beliefs",
        "political news",
        "my health",
        "salary",
        "contact me",
        "a@example.org",
        "123/456/7890",
    ],
)
def test_sensitive_words(text: str) -> None:
    for lang in smart.SUPPORTED:
        assert not page.valid("style", text, lang)


async def test_reasoning_and_page_usage(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    settings = Settings.model_construct(ai_profile_provider="openai", openai_profile_reasoning="low")

    def reply(data: object) -> SimpleNamespace:
        return SimpleNamespace(output_parsed=data, usage=SimpleNamespace(input_tokens=11, output_tokens=9))

    parse = AsyncMock(
        side_effect=[
            reply(
                {
                    "question": "Do you cook?",
                    "starters": ["I cook when…", "I enjoy…", "My favourite dish is…"],
                }
            ),
            reply(
                {
                    "sections": [
                        {"language": "en", "section": "headline", "text": "I cook", "evidence": "cook"}
                    ]
                }
            ),
            reply({"indices": [0]}),
        ]
    )
    client = SimpleNamespace(
        responses=SimpleNamespace(parse=parse),
        moderations=SimpleNamespace(
            create=AsyncMock(return_value=SimpleNamespace(results=[SimpleNamespace(flagged=False)]))
        ),
    )
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kwargs: client)
    caplog.set_level("INFO")
    await smart.Remote(settings).write(
        smart.Context(goal="about_you", locale="en", target="ar", level="a1", interests=[], previous={})
    )
    await page.generate(settings, ["cook private-marker"], None)
    assert parse.await_count == 3
    assert parse.await_args_list[0].kwargs["max_output_tokens"] == 480
    for call in parse.await_args_list:
        assert call.kwargs["reasoning"] == {"effort": "low"}
        assert call.kwargs["store"] is False
    assert "private-marker" not in caplog.text
    assert "latency_ms=" in caplog.text
    assert settings.openai_profile_model in caplog.text
    assert caplog.text.count("tokens_out=9") >= 3
