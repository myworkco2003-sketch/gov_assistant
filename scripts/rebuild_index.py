
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import BASE_DIR, EMBEDDING_DIMENSIONS, EMBED_MODEL
from ingestion.loader import load_services
from ingestion.normalizer import normalize_services
from ingestion.chunker import chunk_services
from ingestion.embedder import embed_texts
from ingestion.indexer import index_chunks


def calculate_sha256(path: Path) -> str:
    sha256 = hashlib.sha256()

    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(block)

    return sha256.hexdigest()


def save_manifest(path: Path, manifest: dict):
    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(path)


def rebuild(version: str):
    release_dir = (
    BASE_DIR
    / "storage"
    / "releases"
    / f"v{version}"
)
    manifest_path = release_dir / "manifest.json"

    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Manifest not found: {manifest_path}"
        )

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    if manifest["release"]["version"] != version:
        raise ValueError(
            "رقم الإصدار في manifest لا يطابق اسم المجلد."
        )

    if manifest["release"].get("status") == "active":
        raise RuntimeError(
            "لا يمكن إعادة بناء إصدار معتمد. أنشئ إصداراً جديداً."
        )

    embedding_config = manifest.get("embedding", {})
    configured_model = EMBED_MODEL.split(":", 1)[0].lower()
    manifest_model = str(embedding_config.get("model", "")).split(":", 1)[0].lower()
    if embedding_config.get("provider") != "ollama" or manifest_model != configured_model:
        raise ValueError("إعداد نموذج Ollama لا يطابق نموذج الإصدار الموجود في manifest.")
    if embedding_config.get("dimensions") != EMBEDDING_DIMENSIONS:
        raise ValueError("أبعاد embedding في manifest لا تطابق EMBEDDING_DIMENSIONS.")

    source_path = BASE_DIR / manifest["source"]["file"]

    if not source_path.exists():
        raise FileNotFoundError(
            f"Source file not found: {source_path}"
        )

    chroma_relative_path = Path(
        manifest["vector_database"]["path"]
    )

    chroma_path = BASE_DIR / chroma_relative_path
    collection_name = manifest["vector_database"]["collection"]

    if chroma_path.exists() and any(chroma_path.iterdir()):
        raise RuntimeError(
            "مجلد ChromaDB يحتوي على بيانات مسبقاً. "
            "لن يتم حذفها أو الكتابة فوقها. "
            "استخدم إصداراً جديداً أو افحص المجلد أولاً."
        )

    print("=" * 55)
    print(f"Building knowledge release: {version}")
    print("=" * 55)

    # 1. قراءة البيانات
    print("\n[1/5] Loading services...")
    raw_services = load_services(source_path)
    print(f"Loaded: {len(raw_services)} services")

    # 2. توحيد البيانات
    print("\n[2/5] Normalizing services...")
    services = normalize_services(raw_services)

    electronic_count = sum(
        service["service_type"] == "إلكترونية"
        for service in services
    )

    paper_count = sum(
        service["service_type"] == "ورقية"
        for service in services
    )

    print(f"Electronic: {electronic_count}")
    print(f"Paper: {paper_count}")

    # 3. تقسيم الخدمات
    print("\n[3/5] Creating chunks...")
    chunks = chunk_services(services)

    if not chunks:
        raise RuntimeError("No chunks were generated.")

    chunk_ids = [chunk["id"] for chunk in chunks]

    if len(chunk_ids) != len(set(chunk_ids)):
        raise RuntimeError("Duplicate chunk IDs detected.")

    print(f"Generated: {len(chunks)} chunks")

    # 4. إنشاء Embeddings
    print("\n[4/5] Creating embeddings...")
    documents = [
        chunk["document"]
        for chunk in chunks
    ]

    embeddings = embed_texts(documents)

    if len(embeddings) != len(chunks):
        raise RuntimeError(
            "Embedding count does not match chunk count."
        )

    dimensions = len(embeddings[0])
    if dimensions != EMBEDDING_DIMENSIONS:
        raise RuntimeError(
            f"Embedding dimensions are {dimensions}; expected {EMBEDDING_DIMENSIONS}."
        )

    print(f"Embeddings created: {len(embeddings)}")
    print(f"Vector dimensions: {dimensions}")

    # 5. تخزين المقاطع في ChromaDB
    print("\n[5/5] Indexing into ChromaDB...")

    result = index_chunks(
        chunks=chunks,
        embeddings=embeddings,
        chroma_path=chroma_path,
        collection_name=collection_name,
    )

    if result["count"] != len(chunks):
        raise RuntimeError(
            "Final ChromaDB count verification failed."
        )

    # تحديث manifest بعد نجاح الفهرسة والتحقق
    manifest["release"]["created_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    manifest["release"]["status"] = "draft"

    manifest["source"]["sha256"] = calculate_sha256(
        source_path
    )

    manifest["statistics"] = {
        "total_services": len(services),
        "electronic_services": electronic_count,
        "paper_services": paper_count,
        "total_chunks": len(chunks),
    }

    manifest["embedding"]["dimensions"] = dimensions

    manifest["vector_database"]["path"] = str(
        chroma_relative_path
    ).replace("\\", "/")

    save_manifest(manifest_path, manifest)

    print("\n" + "=" * 55)
    print("KNOWLEDGE RELEASE BUILT SUCCESSFULLY")
    print("=" * 55)
    print(f"Version: {version}")
    print(f"Services: {len(services)}")
    print(f"Chunks: {result['count']}")
    print(f"Dimensions: {dimensions}")
    print(f"Collection: {collection_name}")
    print(f"Manifest: {manifest_path}")
    print("Status: draft")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Build a versioned knowledge base."
    )

    parser.add_argument(
        "--version",
        default="1.0.0",
        help="Knowledge release version.",
    )

    args = parser.parse_args()

    rebuild(args.version)
