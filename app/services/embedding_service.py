import asyncio
import threading
from pathlib import Path

from fastembed import TextEmbedding
from app.core.config import EMBEDDING_CACHE_DIR, EMBEDDING_THREADS, EMBED_MODEL


class EmbeddingService:
    """Local ONNX embeddings. No Ollama process, HTTP endpoint, or GPU is required."""

    def __init__(self, model_name: str = EMBED_MODEL, cache_dir: Path = EMBEDDING_CACHE_DIR, threads: int = EMBEDDING_THREADS):
        self.model_name = model_name
        self._lock = threading.Lock()
        self._model = TextEmbedding(model_name=model_name, cache_dir=str(cache_dir), threads=threads)

    def _embed_sync(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        with self._lock:
            return [vector.tolist() for vector in self._model.embed(texts)]

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = await asyncio.to_thread(self._embed_sync, texts)
        if len(vectors) != len(texts) or (vectors and not vectors[0]):
            raise RuntimeError("Embedding model returned invalid vectors.")
        return vectors

    async def close(self):
        return None
