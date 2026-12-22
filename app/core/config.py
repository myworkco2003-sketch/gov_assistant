import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env", override=False)

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
APP_DEBUG = os.getenv("APP_DEBUG", "false").strip().lower() in {"1", "true", "yes", "on"}
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()

# Local ONNX embeddings (no Ollama service required)
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-m3").strip()
EMBEDDING_THREADS = int(os.getenv("EMBEDDING_THREADS", "2"))
EMBEDDING_CACHE_DIR = Path(os.getenv(
    "EMBEDDING_CACHE_DIR", str(BASE_DIR / "storage" / "models" / "fastembed")
)).expanduser()

KNOWLEDGE_RELEASE = os.getenv("KNOWLEDGE_RELEASE", "1.1.0").strip().removeprefix("v")
RELEASES_DIR = BASE_DIR / "storage" / "releases"
KNOWLEDGE_RELEASE_DIR = RELEASES_DIR / f"v{KNOWLEDGE_RELEASE}"
KNOWLEDGE_MANIFEST_PATH = KNOWLEDGE_RELEASE_DIR / "manifest.json"

MAX_DISTANCE = float(os.getenv("MAX_DISTANCE", "0.55"))
ALLOWED_ORIGINS = [
    origin.strip() for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:8080").split(",")
    if origin.strip()
]
MAX_MESSAGE_LENGTH = 500
LOGS_DIR = BASE_DIR / "logs"
UNANSWERED_LOG = LOGS_DIR / "unanswered.log"
CONTACT_TEXT = os.getenv(
    "CONTACT_TEXT",
    "يرجى التواصل مع الجهة المختصة في محافظة دمشق للحصول على معلومات إضافية.",
)
SEARCH_K = int(os.getenv("SEARCH_K", "8"))
AMBIGUITY_MARGIN = float(os.getenv("AMBIGUITY_MARGIN", "0.04"))
GROUNDING_DISTANCE = float(os.getenv("GROUNDING_DISTANCE", "0.40"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
CACHE_MAX_ITEMS = int(os.getenv("CACHE_MAX_ITEMS", "2000"))
RATE_LIMIT_CHAT_PER_MINUTE = int(os.getenv("RATE_LIMIT_CHAT_PER_MINUTE", "30"))
RATE_LIMIT_READ_PER_MINUTE = int(os.getenv("RATE_LIMIT_READ_PER_MINUTE", "120"))
TRUST_PROXY = os.getenv("TRUST_PROXY", "false").strip().lower() in {"1", "true", "yes", "on"}

if not EMBED_MODEL:
    raise ValueError("EMBED_MODEL cannot be empty.")
if EMBEDDING_THREADS < 1:
    raise ValueError("EMBEDDING_THREADS must be greater than zero.")
if not KNOWLEDGE_RELEASE:
    raise ValueError("KNOWLEDGE_RELEASE cannot be empty.")
if MAX_DISTANCE < 0:
    raise ValueError("MAX_DISTANCE cannot be negative.")
if GROUNDING_DISTANCE < 0 or AMBIGUITY_MARGIN < 0:
    raise ValueError("GROUNDING_DISTANCE and AMBIGUITY_MARGIN cannot be negative.")
if SEARCH_K <= 0:
    raise ValueError("SEARCH_K must be greater than zero.")

EMBEDDING_CACHE_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
