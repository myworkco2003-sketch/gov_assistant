
import json
from pathlib import Path

import chromadb

from app.core.config import BASE_DIR, TOP_K, KNOWLEDGE_MANIFEST_PATH, KNOWLEDGE_RELEASE


class RetrievalService:
    def __init__(self):
        self.release_version = KNOWLEDGE_RELEASE
        self.manifest_path = KNOWLEDGE_MANIFEST_PATH

        if not self.manifest_path.exists():
            raise FileNotFoundError(
                f"Knowledge manifest not found: {self.manifest_path}"
            )

        manifest = json.loads(
            self.manifest_path.read_text(encoding="utf-8")
        )

        if manifest["release"]["version"] != self.release_version:
            raise ValueError(
                "Knowledge release version does not match manifest."
            )

        vector_config = manifest["vector_database"]

        self.collection_name = vector_config["collection"]

        configured_path = Path(vector_config["path"])

        if configured_path.is_absolute():
            self.chroma_path = configured_path
        else:
            self.chroma_path = BASE_DIR / configured_path

        self.client = chromadb.PersistentClient(
            path=str(self.chroma_path)
        )

        self._collection = None

    @property
    def collection(self):
        if self._collection is None:
            try:
                self._collection = self.client.get_collection(
                    name=self.collection_name
                )
            except Exception as exc:
                raise RuntimeError(
                    f"Knowledge collection '{self.collection_name}' "
                    f"was not found in release {self.release_version}."
                ) from exc

        return self._collection

    def count(self) -> int:
        return self.collection.count()

    def search(
        self,
        query_embedding: list[float],
        top_k: int | None = None,
    ) -> list[dict]:

        if not query_embedding:
            return []

        total = self.count()

        if total == 0:
            return []

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(
                top_k or TOP_K,
                total,
            ),
            include=[
                "documents",
                "metadatas",
                "distances",
            ],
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
            for document, metadata, distance in zip(
                documents,
                metadatas,
                distances,
            )
        ]
