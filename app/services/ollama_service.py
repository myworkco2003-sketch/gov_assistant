import math

import httpx

from app.core.config import (
    EMBEDDING_DIMENSIONS,
    EMBED_MODEL,
    LLM_TIMEOUT,
    OLLAMA_PASSWORD,
    OLLAMA_URL,
    OLLAMA_USERNAME,
)


class OllamaService:
    """الاتصال بـ Ollama لتحويل النصوص إلى BGE-M3 embeddings."""

    def __init__(self):
        auth = None
        if OLLAMA_USERNAME and OLLAMA_PASSWORD:
            auth = httpx.BasicAuth(username=OLLAMA_USERNAME, password=OLLAMA_PASSWORD)

        self.client = httpx.AsyncClient(
            base_url=OLLAMA_URL,
            timeout=LLM_TIMEOUT,
            auth=auth,
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        response = await self.client.post(
            "/api/embed",
            json={"model": EMBED_MODEL, "input": texts},
        )
        response.raise_for_status()

        data = response.json()
        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise ValueError(
                "Ollama returned an invalid embedding count for the submitted texts."
            )

        for index, vector in enumerate(embeddings):
            if not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSIONS:
                actual = len(vector) if isinstance(vector, list) else "invalid"
                raise ValueError(
                    f"Embedding {index} has {actual} dimensions; "
                    f"expected {EMBEDDING_DIMENSIONS}. Check the Ollama model and knowledge release."
                )
            if not all(
                isinstance(value, (int, float)) and math.isfinite(value)
                for value in vector
            ):
                raise ValueError(f"Embedding {index} contains a non-finite or non-numeric value.")

        return embeddings

    async def close(self):
        await self.client.aclose()
