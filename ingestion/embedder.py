from pathlib import Path
from fastembed import TextEmbedding
from app.core.config import EMBEDDING_CACHE_DIR, EMBEDDING_THREADS, EMBED_MODEL

BATCH_SIZE = 32


def embed_texts(texts: list[str], batch_size: int = BATCH_SIZE, model_name: str = EMBED_MODEL, cache_dir: Path = EMBEDDING_CACHE_DIR) -> list[list[float]]:
    """Generate local ONNX embeddings in bounded batches."""
    if not texts:
        return []
    if batch_size < 1:
        raise ValueError("batch_size يجب أن يكون أكبر من صفر.")
    model = TextEmbedding(model_name=model_name, cache_dir=str(cache_dir), threads=EMBEDDING_THREADS)
    vectors: list[list[float]] = []
    total_batches = (len(texts) + batch_size - 1) // batch_size
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        batch_vectors = [vector.tolist() for vector in model.embed(batch)]
        if len(batch_vectors) != len(batch):
            raise ValueError("عدد المتجهات الناتجة لا يطابق عدد النصوص المرسلة.")
        vectors.extend(batch_vectors)
        print(f"Embedding batch {start // batch_size + 1}/{total_batches} ({len(vectors)}/{len(texts)})")
    if len(vectors) != len(texts):
        raise RuntimeError("لم يتم إنشاء Embedding لكل المقاطع.")
    return vectors
