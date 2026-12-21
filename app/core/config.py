import os
from pathlib import Path

from dotenv import load_dotenv


# =========================================================
# Project paths
# =========================================================

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env", override=False)


# =========================================================
# Application
# =========================================================

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()

APP_DEBUG = os.getenv(
    "APP_DEBUG", "false"
).strip().lower() in {"1", "true", "yes", "on"}

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()


# =========================================================
# Ollama
# =========================================================

OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://localhost:11434",
).strip().rstrip("/")

OLLAMA_USERNAME = os.getenv(
    "OLLAMA_USERNAME", ""
).strip()

OLLAMA_PASSWORD = os.getenv(
    "OLLAMA_PASSWORD", ""
)


EMBED_MODEL = os.getenv(
    "EMBED_MODEL",
    "bge-m3",
).strip()

LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "300"))


# =========================================================
# Knowledge Base
# =========================================================

KNOWLEDGE_RELEASE = os.getenv(
    "KNOWLEDGE_RELEASE",
    "1.0.0",
).strip().removeprefix("v")

RELEASES_DIR = BASE_DIR / "storage" / "releases"

KNOWLEDGE_RELEASE_DIR = (
    RELEASES_DIR / f"v{KNOWLEDGE_RELEASE}"
)

KNOWLEDGE_MANIFEST_PATH = (
    KNOWLEDGE_RELEASE_DIR / "manifest.json"
)


# =========================================================
# Retrieval
# =========================================================


MAX_DISTANCE = float(
    os.getenv("MAX_DISTANCE", "0.55")
)




# =========================================================
# API
# =========================================================

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:8080",
    ).split(",")
    if origin.strip()
]

MAX_MESSAGE_LENGTH = 500

# =========================================================
# Logging
# =========================================================

LOGS_DIR = BASE_DIR / "logs"

UNANSWERED_LOG = LOGS_DIR / "unanswered.log"


# =========================================================
# Contact / Fallback
# =========================================================

CONTACT_TEXT = os.getenv(
    "CONTACT_TEXT",
    "يرجى التواصل مع الجهة المختصة في محافظة دمشق للحصول "
    "على معلومات إضافية.",
)

# =========================================================
# Direct answers (no LLM)
# =========================================================

# عدد القطع المسترجعة من البحث
SEARCH_K = int(os.getenv("SEARCH_K", "8"))

# فرق مسافة أصغر من هذا بين أقرب خدمتين = السؤال غامض فنسأل المواطن
AMBIGUITY_MARGIN = float(os.getenv("AMBIGUITY_MARGIN", "0.04"))

# إذا كانت المسافة أكبر من هذا، لا نقبل الخدمة إلا إذا شاركتنا كلمة من السؤال
GROUNDING_DISTANCE = float(os.getenv("GROUNDING_DISTANCE", "0.40"))

CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
CACHE_MAX_ITEMS = int(os.getenv("CACHE_MAX_ITEMS", "2000"))


# =========================================================
# Rate limiting
# =========================================================

# حد الطلبات لكل عنوان IP في الدقيقة (0 = تعطيل)
RATE_LIMIT_CHAT_PER_MINUTE = int(os.getenv("RATE_LIMIT_CHAT_PER_MINUTE", "30"))
RATE_LIMIT_READ_PER_MINUTE = int(os.getenv("RATE_LIMIT_READ_PER_MINUTE", "120"))

# فعّله فقط إذا كان التطبيق خلف nginx/proxy يضبط X-Forwarded-For
TRUST_PROXY = os.getenv("TRUST_PROXY", "false").strip().lower() in {"1", "true", "yes", "on"}


# =========================================================
# Basic configuration validation
# =========================================================

if not OLLAMA_URL:
    raise ValueError("OLLAMA_URL cannot be empty.")

if OLLAMA_URL.startswith("https://"):
    if not OLLAMA_USERNAME or not OLLAMA_PASSWORD:
        raise ValueError(
            "OLLAMA_USERNAME and OLLAMA_PASSWORD are required "
            "when using HTTPS Ollama endpoint."
        )

if not EMBED_MODEL:
    raise ValueError("EMBED_MODEL cannot be empty.")

if LLM_TIMEOUT <= 0:
    raise ValueError("LLM_TIMEOUT must be greater than zero.")

if not KNOWLEDGE_RELEASE:
    raise ValueError("KNOWLEDGE_RELEASE cannot be empty.")

if MAX_DISTANCE < 0:
    raise ValueError("MAX_DISTANCE cannot be negative.")

if GROUNDING_DISTANCE < 0 or AMBIGUITY_MARGIN < 0:
    raise ValueError("GROUNDING_DISTANCE and AMBIGUITY_MARGIN cannot be negative.")

if SEARCH_K <= 0:
    raise ValueError("SEARCH_K must be greater than zero.")

LOGS_DIR.mkdir(parents=True, exist_ok=True)