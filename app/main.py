
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router, chat_service
from app.core.config import ALLOWED_ORIGINS
from pathlib import Path
from fastapi.staticfiles import StaticFiles

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield

    await chat_service.close()


app = FastAPI(
    title="Damascus Government Assistant",
    description="المساعد الذكي لخدمات محافظة دمشق",
    version="2.0.0",
    lifespan=lifespan,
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

BASE_DIR = Path(__file__).resolve().parents[1]

app.mount(
    "/test",
    StaticFiles(directory=BASE_DIR / "static", html=True),
    name="test-ui"
)

app.mount(
    "/widget",
    StaticFiles(directory=BASE_DIR / "static" / "widget"),
    name="widget",
)