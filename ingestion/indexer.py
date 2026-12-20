
from pathlib import Path
from typing import Any

import chromadb


def index_chunks(
    chunks: list[dict[str, Any]],
    embeddings: list[list[float]],
    chroma_path: Path,
    collection_name: str,
    batch_size: int = 100,
) -> dict[str, Any]:
    """
    تخزين المقاطع ومتجهاتها في قاعدة ChromaDB مستقلة للإصدار.

    لا يحذف أي Collection موجودة، ولا يكتب فوق إصدار سابق.
    """

    if not chunks:
        raise ValueError("لا توجد مقاطع لفهرستها.")

    if len(chunks) != len(embeddings):
        raise ValueError(
            "عدد المقاطع لا يطابق عدد المتجهات."
        )

    if batch_size < 1:
        raise ValueError("batch_size يجب أن يكون أكبر من صفر.")

    ids = [chunk["id"] for chunk in chunks]

    if len(ids) != len(set(ids)):
        raise ValueError("توجد معرّفات Chunks مكررة.")

    dimensions = len(embeddings[0])

    if dimensions == 0:
        raise ValueError("المتجهات فارغة.")

    for index, embedding in enumerate(embeddings):
        if len(embedding) != dimensions:
            raise ValueError(
                f"اختلاف أبعاد المتجه في العنصر رقم {index}."
            )

        if not all(
            isinstance(value, (int, float))
            for value in embedding
        ):
            raise ValueError(
                f"المتجه رقم {index} يحتوي قيماً غير رقمية."
            )

    path = Path(chroma_path)
    path.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(
        path=str(path)
    )

    # إنشاء Collection جديدة فقط.
    # إذا كانت موجودة، نتوقف بدلاً من الكتابة فوقها.
    try:
        collection = client.create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
    except Exception as exc:
        raise RuntimeError(
            f"تعذر إنشاء Collection '{collection_name}'. "
            "قد تكون موجودة مسبقاً. لن يتم حذفها أو استبدالها."
        ) from exc

    try:
        total = len(chunks)

        for start in range(0, total, batch_size):
            batch_chunks = chunks[start:start + batch_size]
            batch_embeddings = embeddings[start:start + batch_size]

            collection.add(
                ids=[
                    item["id"]
                    for item in batch_chunks
                ],
                documents=[
                    item["document"]
                    for item in batch_chunks
                ],
                metadatas=[
                    item["metadata"]
                    for item in batch_chunks
                ],
                embeddings=batch_embeddings,
            )

            print(
                f"Indexed {min(start + batch_size, total)}/{total}"
            )

        actual_count = collection.count()

        if actual_count != total:
            raise RuntimeError(
                f"عدد السجلات المخزنة غير صحيح: "
                f"{actual_count} بدلاً من {total}."
            )

        return {
            "collection": collection_name,
            "path": str(path),
            "count": actual_count,
            "dimensions": dimensions,
        }

    except Exception:
        # لا نحذف Collection تلقائياً عند الفشل.
        # تبقى معزولة ضمن مجلد الإصدار ويمكن فحصها.
        raise
