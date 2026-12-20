
import logging

from fastapi import APIRouter, HTTPException

from app.schemas.chat import ChatRequest
from app.services.chat_service import ChatService


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Chat"])

chat_service = ChatService()


@router.post("/chat")
async def chat(request: ChatRequest):
    try:
        history = [
            turn.model_dump()
            for turn in request.history
        ]

        result = await chat_service.answer(
            message=request.message,
            history=history,
        )

        return result

    except Exception:
        logger.exception("Chat request failed.")

        raise HTTPException(
            status_code=503,
            detail=(
                "تعذر معالجة السؤال حالياً. "
                "يرجى المحاولة مرة أخرى لاحقاً."
            ),
        )
