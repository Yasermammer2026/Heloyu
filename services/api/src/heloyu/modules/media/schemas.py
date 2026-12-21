from datetime import datetime

from pydantic import BaseModel


class PhotoOut(BaseModel):
    """The person's photo, without its location: the bytes come from `GET /v1/me/photo`."""

    width: int
    height: int
    updated_at: datetime
