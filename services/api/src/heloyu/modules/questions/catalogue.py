"""The questions about you (ACC-13): a fixed, versioned catalogue.

The wording lives in the apps (`packages/localization`, EN and AR); the server knows each question's
code, kind, choices and limits. Every question accepts "Not sure yet" (`not_sure`), so nobody is forced
to disclose anything. Reused from onboarding and never asked again: languages and level, interests,
modes, formats, availability, comfort and "Why this language?".
"""

from dataclasses import dataclass
from typing import Literal

from heloyu.modules.profiles.models import FREQUENCIES

VERSION = 1
TEXT_LIMIT = 280

Kind = Literal["text", "choice", "multi"]
Code = Literal["about_you", "talk_style", "enjoy_talking", "partner_qualities", "motivation", "frequency"]


@dataclass(frozen=True)
class Question:
    code: Code
    kind: Kind
    choices: tuple[str, ...] = ()
    max_choices: int = 1
    max_chars: int = TEXT_LIMIT


QUESTIONS: tuple[Question, ...] = (
    Question("about_you", "text"),  # describe yourself and how you like to talk
    Question("talk_style", "choice", ("listener", "balanced", "talker")),
    Question("enjoy_talking", "text"),  # topics; the person's interest chips are offered as examples
    Question(
        "motivation",
        "multi",
        ("travel", "family", "work", "study", "culture", "friends", "heritage", "fun", "love"),
        max_chars=140,
        max_choices=3,
    ),
    Question("partner_qualities", "text"),  # what you'd like in a language partner
    # Stored in preferences.frequency, which settings already edit, so it is never asked twice.
    Question("frequency", "choice", FREQUENCIES),
)
BY_CODE: dict[str, Question] = {question.code: question for question in QUESTIONS}
