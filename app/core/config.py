import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env", override=False)

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
# Persist unanswered questions only when explicitly enabled in production.
LOG_UNANSWERED_QUESTIONS = os.getenv(
    "LOG_UNANSWERED_QUESTIONS", "true" if APP_ENV != "production" else "false"
).strip().lower() in {"1", "true", "yes", "on"}
APP_DEBUG = os.getenv("APP_DEBUG", "false").strip().lower() in {"1", "true", "yes", "on"}
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").strip().rstrip("/")
OLLAMA_USERNAME = os.getenv("OLLAMA_USERNAME", "").strip()
OLLAMA_PASSWORD = os.getenv("OLLAMA_PASSWORD", "")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3").strip()
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "1024"))
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "300"))

KNOWLEDGE_RELEASE = os.getenv("KNOWLEDGE_RELEASE", "1.0.0").strip().removeprefix("v")
RELEASES_DIR = BASE_DIR / "storage" / "releases"
KNOWLEDGE_RELEASE_DIR = RELEASES_DIR / f"v{KNOWLEDGE_RELEASE}"
KNOWLEDGE_MANIFEST_PATH = KNOWLEDGE_RELEASE_DIR / "manifest.json"

MAX_DISTANCE = float(os.getenv("MAX_DISTANCE", "0.55"))
GROUNDING_DISTANCE = float(os.getenv("GROUNDING_DISTANCE", "0.40"))
AMBIGUITY_MARGIN = float(os.getenv("AMBIGUITY_MARGIN", "0.04"))
SEARCH_K = int(os.getenv("SEARCH_K", "8"))

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:8080").split(",")
    if origin.strip()
]
MAX_MESSAGE_LENGTH = 500
MAX_REQUEST_BODY_BYTES = int(os.getenv("MAX_REQUEST_BODY_BYTES", "16384"))

LOGS_DIR = BASE_DIR / "logs"
UNANSWERED_LOG = LOGS_DIR / "unanswered.log"

CONTACT_TEXT = os.getenv(
    "CONTACT_TEXT",
    "يرجى التواصل مع الجهة المختصة في محافظة دمشق للحصول "
    "على معلومات إضافية.",
)

CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
CACHE_MAX_ITEMS = int(os.getenv("CACHE_MAX_ITEMS", "2000"))

RATE_LIMIT_CHAT_PER_MINUTE = int(os.getenv("RATE_LIMIT_CHAT_PER_MINUTE", "30"))
RATE_LIMIT_READ_PER_MINUTE = int(os.getenv("RATE_LIMIT_READ_PER_MINUTE", "120"))
TRUST_PROXY = os.getenv("TRUST_PROXY", "false").strip().lower() in {"1", "true", "yes", "on"}

if not OLLAMA_URL:
    raise ValueError("OLLAMA_URL cannot be empty.")
if OLLAMA_URL.startswith("https://") and not (OLLAMA_USERNAME and OLLAMA_PASSWORD):
    raise ValueError("OLLAMA_USERNAME and OLLAMA_PASSWORD are required when using HTTPS Ollama endpoint.")
if not EMBED_MODEL:
    raise ValueError("EMBED_MODEL cannot be empty.")
if EMBEDDING_DIMENSIONS <= 0:
    raise ValueError("EMBEDDING_DIMENSIONS must be greater than zero.")
if LLM_TIMEOUT <= 0:
    raise ValueError("LLM_TIMEOUT must be greater than zero.")
if not KNOWLEDGE_RELEASE:
    raise ValueError("KNOWLEDGE_RELEASE cannot be empty.")
if MAX_DISTANCE < 0 or GROUNDING_DISTANCE < 0 or AMBIGUITY_MARGIN < 0:
    raise ValueError("Retrieval thresholds cannot be negative.")
if SEARCH_K <= 0:
    raise ValueError("SEARCH_K must be greater than zero.")
if MAX_REQUEST_BODY_BYTES <= 0:
    raise ValueError("MAX_REQUEST_BODY_BYTES must be greater than zero.")

LOGS_DIR.mkdir(parents=True, exist_ok=True)
