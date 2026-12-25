"""What may be sent to the AI provider, and nothing else (AI-S04).

Private answers including style and motivation, prompts, app and learning languages, level and interests.
Never a
name, id, e-mail, university, gender, country, photo or message. Obvious contact details are removed
first, even though the app asks people not to write them.
"""

import hashlib
import json
import re
from dataclasses import dataclass

TEXT_QUESTIONS = ("about_you", "enjoy_talking", "partner_qualities")

_EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
_URL = re.compile(r"(?i)\b(?:https?://|www\.)\S+|\b[a-z0-9-]+\.(?:com|net|org|io|me|co|app|ly|gg)(?:/\S*)?\b")
_HANDLE = re.compile(r"(?<!\w)@[A-Za-z0-9_.]{2,}")
# Seven or more digits, allowing spaces, dots, dashes and brackets between them, in any script's digits.
_PHONE = re.compile(r"(?:\+|00)?(?:\d[\s().-]*){7,}\d")


def scrub(text: str) -> str:
    """Removes e-mails, links, handles and phone numbers."""
    for pattern, mark in ((_EMAIL, "[email]"), (_URL, "[link]"), (_HANDLE, "[handle]"), (_PHONE, "[number]")):
        text = pattern.sub(mark, text)
    return text


@dataclass(frozen=True)
class EnrichmentInput:
    """The allowlisted input. `answers` maps question code to scrubbed text; "Not sure yet" is left out."""

    language: str  # e.g. "ar", "arz"
    level: str | None
    answers: dict[str, str]

    def digest(self) -> str:
        """Identifies this exact input: one job per hash, and stale results are recognised."""
        canonical = json.dumps(
            {"language": self.language, "level": self.level, "answers": self.answers},
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(canonical.encode()).hexdigest()


def build_input(language: str, level: str | None, answers: dict[str, str | None]) -> EnrichmentInput:
    kept = {code: scrub(text) for code in TEXT_QUESTIONS if (text := answers.get(code))}
    return EnrichmentInput(language=language, level=level, answers=kept)
