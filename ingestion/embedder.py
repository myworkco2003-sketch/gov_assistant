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


BATCH_SIZE = 32


def embed_texts(
    texts: list[str],
    batch_size: int = BATCH_SIZE,
) -> list[list[float]]:
    """إنشاء BGE-M3 embeddings عبر Ollama على دفعات مع التحقق من الأبعاد."""
    if not texts:
        return []
    if batch_size < 1:
        raise ValueError("batch_size يجب أن يكون أكبر من صفر.")

    all_embeddings = []
    auth = None
    if OLLAMA_USERNAME and OLLAMA_PASSWORD:
        auth = httpx.BasicAuth(username=OLLAMA_USERNAME, password=OLLAMA_PASSWORD)

    with httpx.Client(base_url=OLLAMA_URL, timeout=LLM_TIMEOUT, auth=auth) as client:
        total_batches = (len(texts) + batch_size - 1) // batch_size
        for start in range(0, len(texts), batch_size):
            batch = texts[start:start + batch_size]
            response = client.post(
                "/api/embed",
                json={"model": EMBED_MODEL, "input": batch},
            )
            response.raise_for_status()
            embeddings = response.json().get("embeddings")

            if not isinstance(embeddings, list) or len(embeddings) != len(batch):
                raise ValueError("استجابة Ollama لا تحتوي العدد المتوقع من embeddings.")

            for embedding in embeddings:
                if not isinstance(embedding, list) or len(embedding) != EMBEDDING_DIMENSIONS:
                    raise ValueError(
                        f"أبعاد embedding غير صحيحة؛ المتوقع {EMBEDDING_DIMENSIONS}."
                    )
                if not all(
                    isinstance(value, (int, float)) and math.isfinite(value)
                    for value in embedding
                ):
                    raise ValueError("Ollama أعاد متجهاً يحتوي قيماً غير رقمية أو غير منتهية.")

            all_embeddings.extend(embeddings)
            print(
                f"Embedding batch {start // batch_size + 1}/{total_batches} "
                f"({len(all_embeddings)}/{len(texts)})"
            )

    if len(all_embeddings) != len(texts):
        raise RuntimeError("لم يتم إنشاء Embedding لكل المقاطع.")
    return all_embeddings
