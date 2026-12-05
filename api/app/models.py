from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

Difficulty = Literal["Easy", "Medium", "Hard"]


class SolveIn(BaseModel):
    model_config = {"extra": "ignore"}  # a body user_name is ignored

    site: Literal["leetcode", "neetcode"]
    submission_id: str = Field(min_length=1)
    site_slug: str = Field(min_length=1)
    lang: Optional[str] = None
    started_at: Optional[datetime] = None
    solved_at: datetime
    active_seconds: int = Field(ge=0, le=172800)
    title: Optional[str] = None
    difficulty: Optional[Difficulty] = None
    problem_number: Optional[int] = None
    wall_seconds: Optional[int] = Field(default=None, ge=0)
    attempt_count: Optional[int] = None
    solo_solve: Optional[bool] = None
    used_hints: Optional[bool] = None
    opened_solutions: Optional[bool] = None

    @field_validator("submission_id", mode="before")
    @classmethod
    def _str_id(cls, v):
        return str(v) if isinstance(v, int) else v

    @field_validator("solved_at")
    @classmethod
    def _not_future(cls, v: datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        if v > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("solved_at is in the future")
        return v
