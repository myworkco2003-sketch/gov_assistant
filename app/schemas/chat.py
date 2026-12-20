
from typing import Literal

from pydantic import BaseModel, Field

from app.core.config import (
    MAX_MESSAGE_LENGTH,
    MAX_HISTORY_LENGTH,
    MAX_TURN_LENGTH,
)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(
        min_length=1,
        max_length=MAX_TURN_LENGTH,
    )


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
    )

    history: list[Turn] = Field(
        default_factory=list,
        max_length=MAX_HISTORY_LENGTH,
    )
        # الخدمة التي ظهرت في الرد السابق (لأسئلة المتابعة مثل: وكم الرسوم؟)
    service_id: int | None = Field(default=None, ge=0)
