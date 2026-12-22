from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import MAX_MESSAGE_LENGTH


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
    )

    @field_validator("message", mode="before")
    @classmethod
    def strip_message(cls, value):
        if isinstance(value, str):
            return value.strip()
        return value

    # الخدمة التي ظهرت في الرد السابق (لأسئلة المتابعة مثل: وكم الرسوم؟)
    service_id: int | None = Field(default=None, ge=0)
