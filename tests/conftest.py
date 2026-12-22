import asyncio

import pytest
from fastapi.testclient import TestClient

from app.services import chat_service as cs
from ingestion.chunker import chunk_services


CATALOG = cs.CatalogService()
CHUNKS = chunk_services(CATALOG.services)


class FakeOllama:
    def __init__(self):
        self.calls = 0

    async def embed(self, texts):
        self.calls += 1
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

    def search(self, query_embedding, top_k, query_text=None):
        self.calls += 1
        return self.results[:top_k]


def service_index(name: str) -> int:
    for i, service in enumerate(CATALOG.services):
        if service["name"] == name:
            return i
    raise LookupError(name)


def service_index_containing(fragment: str) -> int:
    for i, service in enumerate(CATALOG.services):
        if fragment in service["name"]:
            return i
    raise LookupError(fragment)


def hit(name_part: str, field: str, distance: float) -> dict:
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
    ollama = FakeOllama()
    service = cs.ChatService(
        ollama=ollama,
        retrieval=retrieval,
        catalog=CATALOG,
    )
    service.fake = retrieval
    service.fake_ollama = ollama
    return service


@pytest.fixture
def client(svc):
    from app.api import chat as api_chat
    from app.main import app

    api_chat.chat_limiter._hits.clear()
    api_chat.read_limiter._hits.clear()
    app.dependency_overrides[api_chat.get_chat_service] = lambda: svc
    yield TestClient(app)
    app.dependency_overrides.clear()
