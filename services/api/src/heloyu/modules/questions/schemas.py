from typing import Literal

from pydantic import BaseModel, Field

from heloyu.modules.questions.catalogue import Code, Kind

State = Literal["draft", "answered", "not_sure"]


class QuestionOut(BaseModel):
    prompt: str | None = None
    starters: list[str] = Field(default_factory=list)
    source: str | None = None
    swaps: int = 0
    followup: bool = False
    code: Code
    kind: Kind
    choices: list[str]
    max_choices: int
    max_chars: int


class AnswerOut(BaseModel):
    question: Code
    state: State
    text: str | None
    choices: list[str]
    revision: int = Field(description="Send it back with the next write of this answer.")


class QuestionsOut(BaseModel):
    notice_accepted: bool
    version: int
    questions: list[QuestionOut]
    answers: list[AnswerOut]
    ready_for_matching: bool = Field(
        description="Onboarding done and every question answered or 'Not sure yet'. Drafts don't count."
    )


class AnswerIn(BaseModel):
    displayed_prompt: str | None = Field(default=None, max_length=140)
    state: State
    text: str | None = Field(default=None, max_length=1000)
    choices: list[str] = Field(default_factory=list, max_length=8)
    revision: int = Field(ge=0, description="The revision this write replaces; 0 for a first answer.")
