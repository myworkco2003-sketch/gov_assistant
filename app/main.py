import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import ALLOWED_ORIGINS, APP_ENV, BASE_DIR, LOG_LEVEL
from app.api.chat import get_chat_service, router


logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

# httpx يسجّل كل طلب إلى Ollama على مستوى INFO: نخفضه لتقليل الضجيج
logging.getLogger("httpx").setLevel(logging.WARNING)

IS_PRODUCTION = APP_ENV == "production"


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