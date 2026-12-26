"""Answers to the questions about you: validation, revision checks and readiness for matching."""

import uuid
from typing import Any

from sqlalchemy import Select, delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.errors import AppError, conflict, invalid, not_found
from heloyu.modules.accounts.models import AccountStatus, ConsentKind, ConsentRecord, User
from heloyu.modules.profiles.models import Preferences
from heloyu.modules.profiles.text import clean, problem
from heloyu.modules.questions.catalogue import BY_CODE, QUESTIONS, VERSION, Question
from heloyu.modules.questions.models import ProfileAnswer, Prompt
from heloyu.modules.questions.schemas import AnswerIn, AnswerOut, QuestionOut, QuestionsOut

FREQUENCY = "frequency"
NOTICE = "introductions-3"


def current_notices() -> Select[uuid.UUID]:
    return select(ConsentRecord.user_id).where(
        ConsentRecord.kind == ConsentKind.AI_PROFILE,
        ConsentRecord.document_version == NOTICE,
        ConsentRecord.revoked_at.is_(None),
    )


async def accepted(session: AsyncSession, user_id: uuid.UUID) -> bool:
    return await session.scalar(current_notices().where(ConsentRecord.user_id == user_id)) is not None


def _changed() -> AppError:
    return conflict("answer_changed", "This answer changed somewhere else. Load it again before saving.")


def question_of(code: str) -> Question:
    question = BY_CODE.get(code)
    if question is None:
        raise not_found("question")
    return question


def _validated(question: Question, data: AnswerIn) -> tuple[str | None, list[str]]:
    """The tidy text and choices to store, or a 422 naming what is wrong."""
    motivation = question.code == "motivation"
    if motivation and data.state == "not_sure":
        raise invalid({"state": ["required"]})
    if data.state == "not_sure":
        return None, []  # one tap: whatever else was sent is dropped
    if question.kind == "text":
        if data.choices:
            raise invalid({"choices": ["not_for_this_question"]})
        body = clean(data.text or "")
        issue = problem(body) or ("too_long" if len(body) > question.max_chars else None)
        if issue is None and data.state == "answered" and not body:
            issue = "required"
        if issue:
            raise invalid({"text": [issue]})
        return body or None, []
    if data.state == "draft":
        raise invalid({"state": ["drafts_are_for_text"]})
    if data.text and not motivation:
        raise invalid({"text": ["not_for_this_question"]})
    choices = list(dict.fromkeys(data.choices))
    if not choices or len(choices) > question.max_choices or len(choices) != len(data.choices):
        raise invalid({"choices": ["wrong_number"]})
    if any(choice not in question.choices for choice in choices):
        raise invalid({"choices": ["unknown_choice"]})
    if motivation:
        words = clean(data.text or "")
        issue = problem(words) or ("too_long" if len(words) > question.max_chars else None)
        if issue or not words:
            raise invalid({"text": [issue or "required"]})
        return words, choices
    return None, choices


async def save(session: AsyncSession, user: User, code: str, data: AnswerIn) -> AnswerOut:
    """Write one answer if `data.revision` is still the stored one (0: no answer stored yet)."""
    question = question_of(code)
    body, choices = _validated(question, data)
    preferences = None
    if code == FREQUENCY:
        preferences = await session.get(Preferences, user.id, with_for_update=True)
        if preferences is None:
            raise conflict("preferences_first", "Choose how you'd like to practise first.")
    # The frequency value lives in preferences.frequency; its row keeps only the state and revision.
    prompt = await session.get(Prompt, (user.id, code, user.language))
    from heloyu.modules.questions.smart import content, stem

    prior = await session.get(ProfileAnswer, (user.id, code)) if data.revision else None
    language = user.language
    starters = prompt.starters if prompt else []
    wording = prompt.wording if prompt else None
    source = prompt.source if prompt else None
    if (
        body
        and data.state == "answered"
        and any(stem(body) == stem(x) for x in (prior.starters if prior else starters))
    ):
        raise invalid({"text": ["unfinished"]})
    version = prompt.version if prompt else None
    if question.kind == "text":
        original = content(user.language).bank[code][0]
        if prior and prior.prompt:
            starters = prior.starters
            wording, source, version = prior.prompt, prior.source, prior.prompt_version
            language = prior.language or language
        elif not wording or data.displayed_prompt == original:
            starters = []
            wording, source, version = original, "bank", 1
        if data.displayed_prompt and data.displayed_prompt != wording:
            raise _changed()
    values = {
        "language": language,
        "starters": starters,
        "prompt": wording,
        "source": source,
        "prompt_version": version,
        "state": data.state,
        "body": body,
        "choices": [] if preferences else choices,
    }
    # One statement either way, so two devices racing can't both win: the database decides.
    if data.revision == 0:
        first = (
            insert(ProfileAnswer)
            .values(user_id=user.id, question=code, revision=1, **values)
            .on_conflict_do_nothing(index_elements=["user_id", "question"])
            .returning(ProfileAnswer.revision)
        )
        revision = (await session.execute(first)).scalar_one_or_none()
    else:
        later = (
            update(ProfileAnswer)
            .where(
                ProfileAnswer.user_id == user.id,
                ProfileAnswer.question == code,
                ProfileAnswer.revision == data.revision,
            )
            .values(revision=ProfileAnswer.revision + 1, **values)
            .returning(ProfileAnswer.revision)
        )
        revision = (await session.execute(later)).scalar_one_or_none()
    if revision is None:
        raise _changed()
    if preferences is not None:
        preferences.frequency = choices[0] if choices else None
    return AnswerOut(question=question.code, state=data.state, text=body, choices=choices, revision=revision)


async def remove(session: AsyncSession, user: User, code: str, revision: int) -> None:
    """Forget an answer ("remove" in How we match you), with the same revision check. Revision 0 removes
    a frequency set only in settings."""
    question_of(code)
    if code == "motivation":
        raise invalid({"motivation": ["required"]})
    stored = await session.scalar(
        select(ProfileAnswer.revision)
        .where(ProfileAnswer.user_id == user.id, ProfileAnswer.question == code)
        .with_for_update()
    )
    preferences = await session.get(Preferences, user.id, with_for_update=True) if code == FREQUENCY else None
    settings_only = stored is None and preferences is not None and preferences.frequency is not None
    if (stored or 0) != revision or (stored is None and not settings_only):
        raise _changed()
    await session.execute(
        delete(ProfileAnswer).where(ProfileAnswer.user_id == user.id, ProfileAnswer.question == code)
    )
    if preferences is not None:
        preferences.frequency = None


async def _answers(session: AsyncSession, user_id: uuid.UUID) -> list[AnswerOut]:
    rows = {
        row.question: row
        for row in (await session.scalars(select(ProfileAnswer).where(ProfileAnswer.user_id == user_id)))
    }
    preferences = await session.get(Preferences, user_id)
    answers: list[AnswerOut] = []
    for question in QUESTIONS:
        row = rows.get(question.code)
        if question.code == FREQUENCY and preferences is not None and preferences.frequency:
            # Set here or in settings: either way it is answered, never asked twice.
            answers.append(
                AnswerOut(
                    question=question.code,
                    state="answered",
                    text=None,
                    choices=[preferences.frequency],
                    revision=row.revision if row else 0,
                )
            )
        elif row is not None and not (question.code == FREQUENCY and row.state == "answered"):
            answers.append(
                AnswerOut.model_validate(
                    {
                        "question": row.question,
                        "state": row.state,
                        "text": row.body,
                        "choices": row.choices,
                        "revision": row.revision,
                    }
                )
            )
    return answers


def _complete(answers: list[AnswerOut]) -> bool:
    done = {
        answer.question
        for answer in answers
        if answer.state in ("answered", "not_sure")
        and (answer.question != "motivation" or (answer.text and answer.choices))
    }
    return all(question.code in done for question in QUESTIONS)


async def finished(session: AsyncSession, user_id: uuid.UUID) -> bool:
    return _complete(await _answers(session, user_id))


async def ready_for_matching(session: AsyncSession, user: User) -> bool:
    """Onboarding finished and every question answered or "Not sure yet". Account status never changes."""
    return (
        user.status == AccountStatus.ACTIVE
        and await accepted(session, user.id)
        and await finished(session, user.id)
    )


async def ready_many(session: AsyncSession, user_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    """`ready_for_matching` for many people at once (matching loads candidates in bulk). The same rule:
    an active account, and every question answered or "Not sure yet", frequency counted from settings."""
    if not user_ids:
        return set()
    active = set(
        await session.scalars(
            select(User.id).where(
                User.id.in_(user_ids), User.id.in_(current_notices()), User.status == AccountStatus.ACTIVE
            )
        )
    )
    done: dict[uuid.UUID, set[str]] = {user_id: set() for user_id in active}
    rows = await session.execute(
        select(ProfileAnswer.user_id, ProfileAnswer.question, ProfileAnswer.state).where(
            ProfileAnswer.user_id.in_(active),
            ProfileAnswer.state.in_(("answered", "not_sure")),
            (ProfileAnswer.question != "motivation")
            | ((ProfileAnswer.body.is_not(None)) & (ProfileAnswer.choices != [])),
        )
    )
    for user_id, question, state in rows.all():
        if not (question == FREQUENCY and state == "answered"):  # an answered frequency lives in settings
            done[user_id].add(question)
    for user_id in await session.scalars(
        select(Preferences.user_id).where(Preferences.user_id.in_(active), Preferences.frequency.is_not(None))
    ):
        done[user_id].add(FREQUENCY)
    codes = {question.code for question in QUESTIONS}
    return {user_id for user_id, answered in done.items() if codes <= answered}


async def questions_out(session: AsyncSession, user: User) -> QuestionsOut:
    answers = await _answers(session, user.id)
    notice = await accepted(session, user.id)
    prompts = {
        p.code: p
        for p in await session.scalars(
            select(Prompt).where(Prompt.user_id == user.id, Prompt.language == user.language)
        )
    }
    stored = {
        a.question: a
        for a in await session.scalars(
            select(ProfileAnswer).where(ProfileAnswer.user_id == user.id, ProfileAnswer.prompt.is_not(None))
        )
    }

    from heloyu.modules.profiles.service import languages_out

    languages = await languages_out(session, user.id, user.language)
    target = next((target.language.name for target in languages.targets if target.active), None)

    def wording(code: str) -> dict[str, Any]:
        if code == "motivation" and target:
            return {"prompt": f"لماذا {target}؟" if user.language == "ar" else f"Why {target}?"}
        if code in stored:
            return {
                "starters": stored[code].starters,
                "prompt": stored[code].prompt,
                "source": stored[code].source,
                "followup": code in prompts and prompts[code].followup,
            }
        if code in prompts:
            p = prompts[code]
            return {
                "starters": p.starters,
                "prompt": p.wording,
                "source": p.source,
                "swaps": p.swaps,
                "followup": p.followup,
            }
        return {}

    return QuestionsOut(
        notice_accepted=notice,
        version=VERSION,
        questions=[
            QuestionOut(
                **wording(question.code),
                code=question.code,
                kind=question.kind,
                choices=list(question.choices),
                max_choices=question.max_choices,
                max_chars=question.max_chars,
            )
            for question in QUESTIONS
        ],
        answers=answers,
        ready_for_matching=notice and user.status == AccountStatus.ACTIVE and _complete(answers),
    )
