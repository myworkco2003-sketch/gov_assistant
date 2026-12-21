from pydantic import BaseModel, Field

from app.core.config import MAX_MESSAGE_LENGTH


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
    )

    # الخدمة التي ظهرت في الرد السابق (لأسئلة المتابعة مثل: وكم الرسوم؟)
    service_id: int | None = Field(default=None, ge=0)