from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from heloyu.core.auth import EligibleAccount
from heloyu.core.errors import ErrorResponse
from heloyu.infrastructure.cache import get_redis
from heloyu.infrastructure.db import get_session
from heloyu.infrastructure.ratelimit import Limit, enforce
from heloyu.modules.accounts.models import AccountStatus
from heloyu.modules.enrichment import jobs
from heloyu.modules.enrichment import service as enrichment
from heloyu.modules.questions import service as questions
from heloyu.modules.questions.schemas import AnswerIn, AnswerOut, QuestionsOut

router = APIRouter(
    tags=["questions"], responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 429)}
)

Session = Annotated[AsyncSession, Depends(get_session)]
RedisClient = Annotated[Redis, Depends(get_redis)]
CodePath = Annotated[str, Path(min_length=2, max_length=32, pattern=r"^[a-z][a-z_]{1,31}$")]
# Drafts save as people type (debounced by the app), so this is generous.
ANSWER_WRITES = Limit("answer_write", 600, 3600)


async def _limit_writes(principal: EligibleAccount, redis: RedisClient) -> None:
    await enforce(redis, ANSWER_WRITES, str(principal.user.id))


Writes = Depends(_limit_writes)


@router.get("/v1/me/questions")
async def read_questions(principal: EligibleAccount, session: Session) -> QuestionsOut:
    """The questions about you, your answers and whether you are ready for matching. Only you see them."""
    return await questions.questions_out(session, principal.user)


@router.put("/v1/me/questions/{code}", dependencies=[Writes])
async def put_answer(
    code: CodePath, data: AnswerIn, principal: EligibleAccount, session: Session
) -> AnswerOut:
    """Save one answer, "Not sure yet" or a draft. 409 `answer_changed` if `revision` is out of date."""
    answer = await questions.save(session, principal.user, code, data)
    # Drafts never reach the AI: only a final answer can change the input of optional AI help.
    wanted = (
        principal.user.status == AccountStatus.ACTIVE
        and data.state != "draft"
        and await enrichment.refresh(session, principal.user)
    )
    await session.commit()
    if wanted:
        jobs.enqueue(principal.user.id)
    return answer


@router.delete("/v1/me/questions/{code}", dependencies=[Writes], status_code=status.HTTP_204_NO_CONTENT)
async def delete_answer(
    code: CodePath,
    principal: EligibleAccount,
    session: Session,
    revision: Annotated[int, Query(ge=0, description="The revision you last read.")],
) -> Response:
    """Remove one answer. You are then not ready for matching until you answer it again."""
    await questions.remove(session, principal.user, code, revision)
    wanted = await enrichment.refresh(session, principal.user)
    await session.commit()
    if wanted:
        jobs.enqueue(principal.user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/v1/me/questions/{code}/prepare", dependencies=[Writes])
async def prepare_question(
    code: CodePath,
    principal: EligibleAccount,
    session: Session,
    redis: RedisClient,
    action: Literal["show", "swap", "easy"] = "show",
) -> QuestionsOut:
    from heloyu.core.config import get_settings
    from heloyu.modules.questions.smart import prepare

    await prepare(session, principal.user, redis, get_settings(), code, action)
    await session.commit()
    return await questions.questions_out(session, principal.user)
