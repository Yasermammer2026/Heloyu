from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from heloyu.modules.enrichment.vocabulary import Category, Communication, Motivation, PartnerPreference, Topic


class Extraction(BaseModel):
    """What the model must return (strict Structured Outputs). An empty list means "unknown"."""

    model_config = ConfigDict(extra="forbid")

    topics: list[Topic] = Field(max_length=8)
    communication: list[Communication] = Field(max_length=4)
    motivations: list[Motivation] = Field(max_length=3)
    partner_preferences: list[PartnerPreference] = Field(max_length=4)


State = Literal["off", "waiting", "working", "ready", "unavailable"]


class Suggestions(BaseModel):
    topics: list[str]
    communication: list[str]
    motivations: list[str]
    partner_preferences: list[str]


class AiProfileOut(BaseModel):
    consent: bool = Field(description="Whether the current introduction notice was accepted.")
    available: bool = Field(description="False while the feature is switched off; answers work just as well.")
    state: State = Field(
        description="off (not chosen), waiting (questions not finished), working, ready, or unavailable."
    )
    suggestions: Suggestions
    removed: Suggestions = Field(description="What the person removed; it stays removed.")


class ConsentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    version: Literal["introductions-2"]
    delete_answers: bool = False


CategoryPath = Category
