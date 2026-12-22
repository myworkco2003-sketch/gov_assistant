import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import ALLOWED_ORIGINS, APP_ENV, BASE_DIR, LOG_LEVEL, MAX_REQUEST_BODY_BYTES
from app.api.chat import get_chat_service, router


logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

# httpx يسجّل كل طلب إلى Ollama على مستوى INFO: نخفضه لتقليل الضجيج
logging.getLogger("httpx").setLevel(logging.WARNING)

IS_PRODUCTION = APP_ENV == "production"

class RequestSecurityMiddleware:
    """Bound API request bodies and add baseline browser security headers."""

    SECURITY_HEADERS = (
        (b"x-content-type-options", b"nosniff"),
        (b"referrer-policy", b"strict-origin-when-cross-origin"),
    )

    def __init__(self, app, max_body_bytes: int):
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secured_send(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {key.lower() for key, _ in headers}
                for key, value in self.SECURITY_HEADERS:
                    if key not in existing:
                        headers.append((key, value))
                # The widget is intended for cross-origin embedding.
                if not path.startswith("/widget/") and b"x-frame-options" not in existing:
                    headers.append((b"x-frame-options", b"DENY"))
                message = {**message, "headers": headers}
            await send(message)

        path = scope.get("path", "")
        if not path.startswith("/api/"):
            await self.app(scope, receive, secured_send)
            return

        # Content-Length is an early-rejection optimization, not the enforcement
        # mechanism: chunked and missing-length requests are counted below too.
        content_length = None
        for key, value in scope.get("headers", []):
            if key.lower() == b"content-length":
                try:
                    content_length = int(value)
                except (TypeError, ValueError):
                    content_length = None
                break
        if content_length is not None and content_length > self.max_body_bytes:
            await self._too_large(secured_send)
            return

        chunks = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            body = message.get("body", b"")
            total += len(body)
            if total > self.max_body_bytes:
                await self._too_large(secured_send)
                return
            chunks.append(message)
            if not message.get("more_body", False):
                break

        index = 0

        async def replay_receive():
            nonlocal index
            if index < len(chunks):
                message = chunks[index]
                index += 1
                return message
            return {"type": "http.request", "body": b"", "more_body": False}

        await self.app(scope, replay_receive, secured_send)

    @staticmethod
    async def _too_large(send):
        body = b'{"detail":"Request body too large"}'
        await send({
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        })
        await send({"type": "http.response.body", "body": body})



@asynccontextmanager
async def lifespan(app: FastAPI):
    # يُنشأ هنا (وليس عند الاستيراد) ليفشل التشغيل مبكرًا إذا الفهرس غير جاهز
    service = get_chat_service()

    yield

    await service.close()


app = FastAPI(
    title="Damascus Government Assistant",
    description="المساعد الذكي لخدمات محافظة دمشق",
    version="2.0.0",
    lifespan=lifespan,
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)


app.add_middleware(RequestSecurityMiddleware, max_body_bytes=MAX_REQUEST_BODY_BYTES)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(router)


@app.get("/")
async def root():
    return {
        "message": "Damascus Government Assistant API",
        "status": "running",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
    }


# الويدجت: يُقدَّم في كل البيئات
app.mount(
    "/widget",
    StaticFiles(directory=BASE_DIR / "static" / "widget"),
    name="widget",
)

# واجهات التجربة: للتطوير فقط
if not IS_PRODUCTION:
    app.mount(
        "/test",
        StaticFiles(directory=BASE_DIR / "static", html=True),
        name="test-ui",
    )