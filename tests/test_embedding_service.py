import asyncio

from app.services import embedding_service


def test_embedding_service_uses_local_fastembed_without_http(monkeypatch, tmp_path):
    class FakeVector:
        def __init__(self, values):
            self.values = values

        def tolist(self):
            return self.values

    class FakeModel:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def embed(self, texts):
            return [FakeVector([0.1, 0.2, 0.3]) for _ in texts]

    monkeypatch.setattr(embedding_service, "TextEmbedding", FakeModel)
    service = embedding_service.EmbeddingService(
        model_name="test-model",
        cache_dir=tmp_path,
        threads=1,
    )
    vectors = asyncio.run(service.embed(["مرحبا", "خدمة حكومية"]))
    assert vectors == [[0.1, 0.2, 0.3], [0.1, 0.2, 0.3]]
    assert service.model_name == "test-model"


def test_empty_embedding_input_does_not_infer(monkeypatch, tmp_path):
    class FailModel:
        def __init__(self, **kwargs):
            raise AssertionError("Model should not be loaded for an empty request.")

    monkeypatch.setattr(embedding_service, "TextEmbedding", FailModel)
    service = embedding_service.EmbeddingService(cache_dir=tmp_path)
    assert asyncio.run(service.embed([])) == []
