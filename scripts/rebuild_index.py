import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import BASE_DIR, EMBED_MODEL
from ingestion.loader import load_services
from ingestion.normalizer import normalize_services
from ingestion.chunker import chunk_services
from ingestion.embedder import embed_texts
from ingestion.indexer import index_chunks


def calculate_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def save_manifest(path: Path, manifest: dict):
    temporary_path = path.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary_path.replace(path)


def rebuild(version: str):
    release_dir = BASE_DIR / "storage" / "releases" / f"v{version}"
    manifest_path = release_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["release"]["version"] != version:
        raise ValueError("رقم الإصدار في manifest لا يطابق اسم المجلد.")
    if manifest["release"].get("status") == "active":
        raise RuntimeError("لا يمكن إعادة بناء إصدار معتمد. أنشئ إصداراً جديداً.")

    source_path = BASE_DIR / manifest["source"]["file"]
    if not source_path.exists():
        raise FileNotFoundError(f"Source file not found: {source_path}")

    embedding_config = manifest.get("embedding", {})
    if embedding_config.get("provider") != "fastembed":
        raise ValueError("This release is not configured for FastEmbed.")
    if embedding_config.get("model") != EMBED_MODEL:
        raise ValueError("EMBED_MODEL does not match the model in the release manifest.")

    chroma_relative_path = Path(manifest["vector_database"]["path"])
    chroma_path = BASE_DIR / chroma_relative_path
    collection_name = manifest["vector_database"]["collection"]
    if chroma_path.exists() and any(chroma_path.iterdir()):
        raise RuntimeError(
            "مجلد ChromaDB يحتوي على بيانات مسبقاً. لن يتم حذفها أو الكتابة فوقها. "
            "استخدم إصداراً جديداً أو افحص المجلد أولاً."
        )

    print("=" * 55)
    print(f"Building knowledge release: {version}")
    print("=" * 55)

    print("\n[1/5] Loading services...")
    raw_services = load_services(source_path)
    print(f"Loaded: {len(raw_services)} services")

    print("\n[2/5] Normalizing services...")
    services = normalize_services(raw_services)
    electronic_count = sum(s["service_type"] == "إلكترونية" for s in services)
    paper_count = sum(s["service_type"] == "ورقية" for s in services)
    print(f"Electronic: {electronic_count}; paper: {paper_count}")

    print("\n[3/5] Creating service-section chunks...")
    chunks = chunk_services(services)
    if not chunks:
        raise RuntimeError("No chunks were generated.")
    ids = [chunk["id"] for chunk in chunks]
    if len(ids) != len(set(ids)):
        raise RuntimeError("Duplicate chunk IDs detected.")
    print(f"Generated: {len(chunks)} chunks")

    print("\n[4/5] Creating local FastEmbed vectors...")
    embeddings = embed_texts([chunk["document"] for chunk in chunks])
    if len(embeddings) != len(chunks):
        raise RuntimeError("Embedding count does not match chunk count.")
    dimensions = len(embeddings[0])
    if dimensions != int(embedding_config["dimensions"]):
        raise RuntimeError(
            f"Model dimension mismatch: manifest={embedding_config['dimensions']}, actual={dimensions}"
        )
    print(f"Vectors: {len(embeddings)}; dimensions: {dimensions}")

    print("\n[5/5] Indexing into ChromaDB...")
    result = index_chunks(
        chunks=chunks,
        embeddings=embeddings,
        chroma_path=chroma_path,
        collection_name=collection_name,
    )
    if result["count"] != len(chunks) or result["dimensions"] != dimensions:
        raise RuntimeError("Final ChromaDB verification failed.")

    manifest["release"]["created_at"] = datetime.now(timezone.utc).isoformat()
    manifest["release"]["status"] = "draft"
    manifest["source"]["sha256"] = calculate_sha256(source_path)
    manifest["statistics"] = {
        "total_services": len(services),
        "electronic_services": electronic_count,
        "paper_services": paper_count,
        "total_chunks": len(chunks),
    }
    manifest["embedding"]["dimensions"] = dimensions
    manifest["vector_database"]["path"] = str(chroma_relative_path).replace("\\", "/")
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
    parser = argparse.ArgumentParser(description="Build a versioned FastEmbed knowledge base.")
    parser.add_argument("--version", default="1.1.0", help="Knowledge release version.")
    rebuild(parser.parse_args().version)
