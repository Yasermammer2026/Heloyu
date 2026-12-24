"""Where a person's data lives, and what happens to each piece on export and on deletion (DATA-03).

One list drives both the export and the deletion, and a test checks that every table pointing at
`users` is listed here, so a new table can't be forgotten by either."""

from dataclasses import dataclass, field
from typing import Literal, cast

from sqlalchemy import ColumnElement, Table

from heloyu.infrastructure.db import Base
from heloyu.modules.accounts.models import ConsentRecord
from heloyu.modules.enrichment.models import ProfileEnrichment
from heloyu.modules.introductions.models import IntroductionParticipant, MatchRequest, PairExclusion
from heloyu.modules.languages.models import WaitlistEntry
from heloyu.modules.media.models import MediaObject
from heloyu.modules.privacy.models import AccountDeletion, DataExport
from heloyu.modules.profiles.models import (
    FieldVisibility,
    Preferences,
    Profile,
    ProfilePage,
    UserInterest,
    UserLanguage,
    UserSettings,
)
from heloyu.modules.questions.models import ProfileAnswer, Prompt
from heloyu.modules.rooms.models import CloseGrant, RoomMember
from heloyu.modules.safety.models import (
    Appeal,
    Block,
    ModerationCase,
    Report,
    Restriction,
    SupportRequest,
)
from heloyu.modules.test_people.models import TestPerson
from heloyu.modules.universities.models import InviteAttribution, UniversityMembership

OnDelete = Literal["delete", "keep"]


@dataclass(frozen=True)
class Owned:
    """Rows a person owns through `owner`. `keep` rows stay linked to the account's tombstone, which holds
    no personal data, so they remain only as pseudonymous safety records."""

    model: type[Base]
    owner: str
    on_delete: OnDelete = "delete"
    export: bool = True
    exclude: frozenset[str] = field(default_factory=frozenset)

    @property
    def table(self) -> Table:
        return cast(Table, self.model.__table__)

    @property
    def column(self) -> ColumnElement[object]:
        return self.table.c[self.owner]


OWNED: tuple[Owned, ...] = (
    Owned(ProfilePage, "user_id"),
    Owned(Profile, "user_id"),
    Owned(UserLanguage, "user_id"),
    Owned(UserInterest, "user_id"),
    Owned(Preferences, "user_id"),
    Owned(FieldVisibility, "user_id"),
    Owned(UserSettings, "user_id"),
    Owned(Prompt, "user_id"),
    Owned(ProfileAnswer, "user_id"),
    Owned(ProfileEnrichment, "user_id", exclude=frozenset({"input_hash", "lease_until"})),
    Owned(WaitlistEntry, "user_id"),
    Owned(ConsentRecord, "user_id"),  # after the waiting list, which points at its consent
    Owned(UniversityMembership, "user_id", exclude=frozenset({"email_hash"})),
    Owned(InviteAttribution, "user_id"),
    Owned(MediaObject, "owner_id", exclude=frozenset({"storage_key"})),
    # Matching: their own requests and answers, the rooms they joined, the Close access they gave.
    Owned(MatchRequest, "user_id"),
    Owned(IntroductionParticipant, "user_id", exclude=frozenset({"notify_after"})),
    # Their own break (CIR-10) is theirs; whose partner place a room holds is internal bookkeeping.
    Owned(RoomMember, "user_id", exclude=frozenset({"holds_place"})),
    Owned(CloseGrant, "owner_id"),
    Owned(Block, "blocker_id"),
    Owned(Appeal, "user_id", exclude=frozenset({"decided_by"})),
    Owned(SupportRequest, "user_id"),
    Owned(DataExport, "user_id", export=False, exclude=frozenset({"storage_key", "link_hash"})),
    # Safety records: exported (the person's own words), kept pseudonymised after deletion.
    Owned(
        Report,
        "reporter_id",
        on_delete="keep",
        exclude=frozenset(
            {"subject_id", "case_id", "hello_snapshot", "page_snapshot"}
        ),  # the other person's words
    ),
    Owned(
        Restriction, "user_id", on_delete="keep", exclude=frozenset({"created_by", "lifted_by", "case_id"})
    ),
    Owned(AccountDeletion, "user_id", on_delete="keep", export=False),
    # Local development only (4.8): the test people made for this account, and a test person's own row.
    Owned(TestPerson, "owner_id", export=False),
    Owned(TestPerson, "user_id", export=False),
)

# Rows about the person that other people created. Not exported (they would reveal others' actions,
# such as who reported or blocked them); on deletion blocks of them go, safety records stay pseudonymous.
ABOUT_THEM: tuple[Owned, ...] = (
    Owned(Block, "blocked_id", export=False),
    # Who may not be introduced to whom would reveal another person's "Not now" or block.
    Owned(PairExclusion, "user_low", export=False),
    Owned(PairExclusion, "user_high", export=False),
    Owned(CloseGrant, "viewer_id", export=False),
    Owned(Report, "subject_id", on_delete="keep", export=False),
    Owned(ModerationCase, "subject_id", on_delete="keep", export=False),
)
