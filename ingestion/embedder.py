
import httpx

from app.core.config import (
    OLLAMA_URL,
    EMBED_MODEL,
    LLM_TIMEOUT,
)


BATCH_SIZE = 32


def embed_texts(
    texts: list[str],
    batch_size: int = BATCH_SIZE,
) -> list[list[float]]:
    """
    تحويل النصوص إلى Embeddings باستخدام Ollama وBGE-M3.
    تتم المعالجة على دفعات.
    """

    if not texts:
        return []

    if batch_size < 1:
        raise ValueError("batch_size يجب أن يكون أكبر من صفر.")

    all_embeddings = []

    with httpx.Client(
        base_url=OLLAMA_URL,
        timeout=LLM_TIMEOUT,
    ) as client:

        total_batches = (
            len(texts) + batch_size - 1
        ) // batch_size

        for start in range(0, len(texts), batch_size):
            batch = texts[start:start + batch_size]

            response = client.post(
                "/api/embed",
                json={
                    "model": EMBED_MODEL,
                    "input": batch,
                },
            )

            response.raise_for_status()

            data = response.json()
            embeddings = data.get("embeddings")

            if not isinstance(embeddings, list):
                raise ValueError(
                    "استجابة Ollama لا تحتوي على embeddings صالحة."
                )

            if len(embeddings) != len(batch):
                raise ValueError(
                    "عدد المتجهات الناتجة لا يطابق عدد النصوص المرسلة."
                )

            for embedding in embeddings:
                if (
                    not isinstance(embedding, list)
                    or not embedding
                    or not all(
                        isinstance(value, (int, float))
                        for value in embedding
                    )
                ):
                    raise ValueError(
                        "Ollama أعاد متجهاً رقمياً غير صالح."
                    )

            all_embeddings.extend(embeddings)

            batch_number = start // batch_size + 1

            print(
                f"Embedding batch {batch_number}/{total_batches} "
                f"({len(all_embeddings)}/{len(texts)})"
            )

    if len(all_embeddings) != len(texts):
        raise RuntimeError(
            "لم يتم إنشاء Embedding لكل المقاطع."
        )

    return all_embeddings
