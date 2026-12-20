import httpx

from app.core.config import (
    OLLAMA_URL,
    OLLAMA_USERNAME,
    OLLAMA_PASSWORD,
    CHAT_MODEL,
    EMBED_MODEL,
    LLM_TIMEOUT,
    NUM_CTX,
)


class OllamaService:
    def __init__(self):
        auth = None

        if OLLAMA_USERNAME and OLLAMA_PASSWORD:
            auth = httpx.BasicAuth(
                username=OLLAMA_USERNAME,
                password=OLLAMA_PASSWORD,
            )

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
            json={
                "model": EMBED_MODEL,
                "input": texts,
            },
        )

        response.raise_for_status()

        data = response.json()
        embeddings = data.get("embeddings", [])

        if len(embeddings) != len(texts):
            raise ValueError(
                "Ollama returned a different number of embeddings "
                "than the number of input texts."
            )

        return embeddings

    async def chat(
        self,
        messages: list[dict[str, str]],
    ) -> str:
        response = await self.client.post(
            "/api/chat",
            json={
                "model": CHAT_MODEL,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_ctx": NUM_CTX,
                },
            },
        )

        response.raise_for_status()

        data = response.json()

        return data.get("message", {}).get("content", "").strip()

    async def close(self):
        await self.client.aclose()
