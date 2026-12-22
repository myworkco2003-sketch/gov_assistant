import logging
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import RATE_LIMIT_CHAT_PER_MINUTE, RATE_LIMIT_READ_PER_MINUTE
from app.core.ratelimit import RateLimiter
from app.schemas.chat import ChatRequest
from app.services.chat_service import ChatService


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Chat"])

chat_limiter = RateLimiter(RATE_LIMIT_CHAT_PER_MINUTE)
read_limiter = RateLimiter(RATE_LIMIT_READ_PER_MINUTE)


@lru_cache
def get_chat_service() -> ChatService:
    """نسخة واحدة من الخدمة. تُنشأ عند الإقلاع (انظر lifespan في main.py)."""
    return ChatService()


@router.post("/chat", dependencies=[Depends(chat_limiter)])
async def chat(
    request: ChatRequest,
    service: ChatService = Depends(get_chat_service),
):
    try:
        return await service.answer(
            message=request.message,
            service_id=request.service_id,
        )

    except Exception:
        logger.exception("Chat request failed.")

        raise HTTPException(
            status_code=503,
            detail="تعذر معالجة السؤال حالياً. يرجى المحاولة مرة أخرى لاحقاً.",
        )


@router.get("/services", dependencies=[Depends(read_limiter)])
async def list_services(service: ChatService = Depends(get_chat_service)):
    return service.list_services()


@router.get(
    "/services/{service_id}/sections/{section}",
    dependencies=[Depends(read_limiter)],
)
async def service_section(
    service_id: int,
    section: str,
    service: ChatService = Depends(get_chat_service),
):
    result = service.section_answer(service_id, section)

    if result is None:
        raise HTTPException(status_code=404, detail="الخدمة أو القسم غير موجود.")

    return result