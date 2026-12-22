import hashlib
import json
from pathlib import Path

import chromadb

from app.core.config import (
    BASE_DIR,
    EMBEDDING_DIMENSIONS,
    EMBED_MODEL,
    KNOWLEDGE_MANIFEST_PATH,
    KNOWLEDGE_RELEASE,
)


def _model_family(name: str) -> str:
    """اعتبار bge-m3 و bge-m3:latest النموذج نفسه."""
    return str(name).strip().split(":", 1)[0].lower()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class RetrievalService:
    def __init__(self):
        self.release_version = KNOWLEDGE_RELEASE
        self.manifest_path = KNOWLEDGE_MANIFEST_PATH
        if not self.manifest_path.exists():
            raise FileNotFoundError(f"Knowledge manifest not found: {self.manifest_path}")

        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        release = manifest.get("release", {})
        if release.get("version") != self.release_version:
            raise ValueError("Knowledge release version does not match manifest.")

        embedding_config = manifest.get("embedding", {})
        if embedding_config.get("provider") != "ollama":
            raise ValueError("Knowledge release was not built with the Ollama embedding provider.")
        if _model_family(embedding_config.get("model", "")) != _model_family(EMBED_MODEL):
            raise ValueError(
                "Configured Ollama model does not match the model used to build this knowledge release."
            )
        if embedding_config.get("dimensions") != EMBEDDING_DIMENSIONS:
            raise ValueError(
                "Configured embedding dimensions do not match the knowledge manifest."
            )

        source_config = manifest.get("source", {})
        source_path = BASE_DIR / source_config.get("file", "")
        if not source_path.is_file():
            raise FileNotFoundError(f"Knowledge source file not found: {source_path}")
        expected_sha = source_config.get("sha256", "")
        actual_sha = _sha256(source_path)
        if not expected_sha or actual_sha != expected_sha:
            raise ValueError(
                "Knowledge source checksum does not match the manifest. "
                "Review the source and build a new knowledge release."
            )

        vector_config = manifest.get("vector_database", {})
        if vector_config.get("provider") != "chromadb":
            raise ValueError("Unsupported vector database provider in knowledge manifest.")
        if vector_config.get("distance_metric") != "cosine":
            raise ValueError("Knowledge collection must use cosine distance.")

        self.collection_name = vector_config["collection"]
        configured_path = Path(vector_config["path"])
        self.chroma_path = (
            configured_path if configured_path.is_absolute() else BASE_DIR / configured_path
        )
        self.client = chromadb.PersistentClient(path=str(self.chroma_path))
        self._collection = None

    @property
    def collection(self):
        if self._collection is None:
            try:
                collection = self.client.get_collection(name=self.collection_name)
            except Exception as exc:
                raise RuntimeError(
                    f"Knowledge collection '{self.collection_name}' "
                    f"was not found in release {self.release_version}."
                ) from exc

            count = collection.count()
            if count <= 0:
                raise RuntimeError(
                    f"Knowledge collection '{self.collection_name}' is empty."
                )

            sample = collection.get(limit=1, include=["embeddings"]).get("embeddings")
            if sample is None or len(sample) == 0 or len(sample[0]) != EMBEDDING_DIMENSIONS:
                actual = len(sample[0]) if sample is not None and len(sample) else "missing"
                raise RuntimeError(
                    f"Stored vector dimension is {actual}; expected {EMBEDDING_DIMENSIONS}."
                )
            self._collection = collection

        return self._collection

    def count(self) -> int:
        return self.collection.count()

    def search(self, query_embedding: list[float], top_k: int) -> list[dict]:
        if not query_embedding:
            return []
        if len(query_embedding) != EMBEDDING_DIMENSIONS:
            raise ValueError(
                f"Query vector dimension is {len(query_embedding)}; "
                f"expected {EMBEDDING_DIMENSIONS}."
            )
        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        total = self.count()
        if total == 0:
            return []

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, total),
            include=["documents", "metadatas", "distances"],
        )
        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        return [
            {
                "document": document,
                "metadata": metadata or {},
                "distance": distance,
            }
            for document, metadata, distance in zip(documents, metadatas, distances)
        ]
