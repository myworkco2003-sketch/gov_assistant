import asyncio

import pytest

from app.core.config import EMBEDDING_DIMENSIONS
from app.services.ollama_service import OllamaService


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeClient:
    def __init__(self, payload):
        self.payload = payload
        self.closed = False

    async def post(self, path, json):
        assert path == "/api/embed"
        assert json["model"]
        return FakeResponse(self.payload)

    async def aclose(self):
        self.closed = True


def test_ollama_embedding_validates_expected_dimension():
    service = OllamaService()
    service.client = FakeClient({"embeddings": [[0.1] * EMBEDDING_DIMENSIONS]})
    vectors = asyncio.run(service.embed(["اختبار"]))
    assert len(vectors) == 1
    assert len(vectors[0]) == EMBEDDING_DIMENSIONS


def test_ollama_embedding_rejects_wrong_dimension():
    service = OllamaService()
    service.client = FakeClient({"embeddings": [[0.1] * 384]})
    with pytest.raises(ValueError, match="dimensions"):
        asyncio.run(service.embed(["اختبار"]))


def test_ollama_embedding_rejects_wrong_embedding_count():
    service = OllamaService()
    service.client = FakeClient({"embeddings": []})
    with pytest.raises(ValueError, match="embedding count"):
        asyncio.run(service.embed(["اختبار"]))
