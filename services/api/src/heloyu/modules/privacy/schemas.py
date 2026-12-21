from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from heloyu.modules.accounts.models import ConsentKind
from heloyu.modules.privacy.models import ExportStatus


class ConsentOut(BaseModel):
    kind: ConsentKind
    version: str | None
    source: str
    granted_at: datetime
    revoked_at: datetime | None
    optional: bool  # optional processing can be withdrawn here; the rest needs account deletion


class ExportOut(BaseModel):
    status: ExportStatus | Literal["none"]
    requested_at: datetime | None
    ready_at: datetime | None
    expires_at: datetime | None


class ExportLinkOut(BaseModel):
    """Open `path` on the API (in a browser) to download once, before `expires_at`."""

    path: str
    expires_at: datetime


class DeletionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal[True]


class DeletionOut(BaseModel):
    scheduled_for: datetime | None
    requested_at: datetime | None
