from typing import Literal

from pydantic import Field

from schemas.base import Strict


class RejudgeRequest(Strict):
    server: Literal["judge", "ollama"] = "judge"
    model: str = Field(min_length=1, max_length=128)
