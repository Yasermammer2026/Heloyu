"""The e-mail about a new introduction (brief §2.11): content-free, after quiet hours, at most once.

Each notice is claimed (`notified_at` set and committed) before it is sent, so a retry, a second worker
or a crash can never send it twice; a failed send is not retried. Nothing goes when the person turned
these e-mails off, when the introduction has ended or been answered, or to test people.
"""

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from heloyu.infrastructure.email import EmailSender, deliver
from heloyu.infrastructure.models import utcnow
from heloyu.integrations.auth_provider import AuthProviderError, AuthProviderUnavailableError, GoTrueClient
from heloyu.modules.accounts.models import AccountStatus, User
from heloyu.modules.auth import emails
from heloyu.modules.introductions.service import due_notices
from heloyu.modules.profiles.models import UserSettings

logger = logging.getLogger(__name__)


async def send_due(
    sessions: async_sessionmaker[AsyncSession],
    provider: GoTrueClient,
    sender: EmailSender,
    now: datetime | None = None,
) -> int:
    now = now or utcnow()
    async with sessions() as session:
        claimed = await due_notices(session, now)
        if not claimed:
            return 0
        people = {
            user.id: user
            for user in await session.scalars(
                select(User).where(
                    User.id.in_([user_id for _, user_id in claimed]),
                    User.status == AccountStatus.ACTIVE,
                    User.is_fictional.is_(False),
                )
            )
        }
        off = set(
            await session.scalars(
                select(UserSettings.user_id).where(
                    UserSettings.user_id.in_(list(people)), UserSettings.notify_new_introductions.is_(False)
                )
            )
        )
    sent = 0
    for _, user_id in claimed:
        user = people.get(user_id)
        if user is None or user_id in off:
            continue
        try:
            email = (await provider.get_user(str(user.auth_subject))).email
        except (AuthProviderError, AuthProviderUnavailableError) as error:
            logger.warning("Introduction notice not sent: %s", type(error).__name__)
            continue
        if email:
            await deliver(sender, emails.render("introduction", email, user.language))
            sent += 1
    return sent
