import asyncio

import pytest
from fastapi.testclient import TestClient

from app.services import chat_service as cs
from ingestion.chunker import chunk_services


# ---------------------------------------------------------------
# نسخ وهمية: الاختبارات لا تحتاج Ollama ولا فهرس Chroma
# ---------------------------------------------------------------
CATALOG = cs.CatalogService()
CHUNKS = chunk_services(CATALOG.services)


class FakeOllama:
    async def embed(self, texts):
        return [[0.1] for _ in texts]

    async def close(self):
        pass


class FakeRetrieval:
    """نتائج البحث تحددها كل حالة اختبار بنفسها (المسافة جزء من السيناريو)."""

    def __init__(self):
        self.results = []
        self.calls = 0

    def count(self):
        return len(CHUNKS)

    def search(self, query_embedding, top_k):
        self.calls += 1
        return self.results[:top_k]


def service_index(name: str) -> int:
    """رقم الخدمة باسمها الدقيق (كما في ملف الخدمات)."""
    for i, service in enumerate(CATALOG.services):
        if service["name"] == name:
            return i
    raise LookupError(name)


def hit(name_part: str, field: str, distance: float) -> dict:
    """نتيجة بحث وهمية: قطعة حقيقية من خدمة اسمها يحتوي name_part."""
    for chunk in CHUNKS:
        meta = chunk["metadata"]
        if name_part in meta["service"] and meta["field"] == field:
            return {
                "document": chunk["document"],
                "metadata": meta,
                "distance": distance,
            }
    raise LookupError(f"{name_part}/{field}")


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def svc(tmp_path, monkeypatch):
    monkeypatch.setattr(cs, "UNANSWERED_LOG", tmp_path / "unanswered.log")
    retrieval = FakeRetrieval()
    service = cs.ChatService(
        ollama=FakeOllama(),
        retrieval=retrieval,
        catalog=CATALOG,
    )
    service.fake = retrieval
    return service


@pytest.fixture
def client(svc):
    from app.api import chat as api_chat
    from app.main import app

    api_chat.chat_limiter._hits.clear()
    api_chat.read_limiter._hits.clear()
    app.dependency_overrides[api_chat.get_chat_service] = lambda: svc

    # بدون "with": لا يُشغَّل lifespan (لا ينشئ الخدمة الحقيقية)
    yield TestClient(app)

    app.dependency_overrides.clear()