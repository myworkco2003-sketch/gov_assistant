import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import chromadb

from app.core.config import BASE_DIR, EMBED_MODEL, KNOWLEDGE_MANIFEST_PATH, KNOWLEDGE_RELEASE
from app.core.text import normalize_ar


class RetrievalService:
    """Version-checked Chroma retrieval with a lightweight BM25 lexical boost."""

    def __init__(self):
        self.release_version = KNOWLEDGE_RELEASE
        self.manifest_path = KNOWLEDGE_MANIFEST_PATH
        if not self.manifest_path.exists():
            raise FileNotFoundError(f"Knowledge manifest not found: {self.manifest_path}")
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        if self.manifest["release"]["version"] != self.release_version:
            raise ValueError("Knowledge release version does not match manifest.")
        embedding_config = self.manifest.get("embedding", {})
        if embedding_config.get("provider") != "fastembed" or embedding_config.get("model") != EMBED_MODEL:
            raise ValueError("Embedding provider/model does not match the selected knowledge release.")
        source_path = BASE_DIR / self.manifest["source"]["file"]
        if not source_path.exists():
            raise FileNotFoundError(f"Knowledge source file not found: {source_path}")
        if self._sha256(source_path) != self.manifest["source"].get("sha256"):
            raise ValueError("Knowledge source checksum mismatch. Build a new release before startup.")
        vector_config = self.manifest["vector_database"]
        self.collection_name = vector_config["collection"]
        configured_path = Path(vector_config["path"])
        self.chroma_path = configured_path if configured_path.is_absolute() else BASE_DIR / configured_path
        self.client = chromadb.PersistentClient(path=str(self.chroma_path))
        self._collection = None
        self._count = None
        self._corpus_cache = None

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    @property
    def collection(self):
        if self._collection is None:
            try:
                self._collection = self.client.get_collection(name=self.collection_name)
            except Exception as exc:
                raise RuntimeError(f"Knowledge collection '{self.collection_name}' was not found in release {self.release_version}.") from exc
        return self._collection

    def count(self) -> int:
        if self._count is None:
            self._count = self.collection.count()
            if self._count <= 0:
                raise RuntimeError("The selected knowledge collection is empty.")
            sample = self.collection.get(limit=1, include=["embeddings"])
            vectors = sample.get("embeddings")
            if vectors is None or len(vectors) != 1:
                raise RuntimeError("Could not validate knowledge vector dimensions.")
            expected = int(self.manifest["embedding"]["dimensions"])
            if len(vectors[0]) != expected:
                raise ValueError(f"Index dimension mismatch: manifest={expected}, stored={len(vectors[0])}.")
        return self._count

    def _load_corpus(self):
        if self._corpus_cache is None:
            data = self.collection.get(include=["documents", "metadatas", "embeddings"])
            self._corpus_cache = {
                item_id: {
                    "document": document or "",
                    "metadata": metadata or {},
                    "embedding": embedding.tolist() if hasattr(embedding, "tolist") else list(embedding),
                }
                for item_id, document, metadata, embedding in zip(
                    data["ids"], data["documents"], data["metadatas"], data["embeddings"]
                )
            }
        return self._corpus_cache

    @staticmethod
    def _tokens(text: str) -> list[str]:
        return [token for token in normalize_ar(text).split() if len(token) >= 2]

    @staticmethod
    def _cosine_distance(left: list[float], right: list[float]) -> float:
        dot = sum(a * b for a, b in zip(left, right))
        left_norm = math.sqrt(sum(a * a for a in left))
        right_norm = math.sqrt(sum(b * b for b in right))
        if not left_norm or not right_norm:
            return 1.0
        return max(0.0, 1.0 - dot / (left_norm * right_norm))

    def _bm25_scores(self, query_text: str, corpus: dict) -> dict[str, float]:
        query_terms = set(self._tokens(query_text))
        if not query_terms:
            return {}
        tokenized = {item_id: self._tokens(item["document"]) for item_id, item in corpus.items()}
        total_docs = len(tokenized)
        avg_len = sum(map(len, tokenized.values())) / max(total_docs, 1)
        document_frequency = Counter(term for tokens in tokenized.values() for term in set(tokens))
        scores = {}
        k1, b = 1.5, 0.75
        for item_id, tokens in tokenized.items():
            frequencies = Counter(tokens)
            length = len(tokens)
            score = 0.0
            for term in query_terms:
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                df = document_frequency[term]
                idf = math.log(1 + (total_docs - df + 0.5) / (df + 0.5))
                denominator = frequency + k1 * (1 - b + b * length / max(avg_len, 1))
                score += idf * frequency * (k1 + 1) / denominator
            if score:
                scores[item_id] = score
        return scores

    def search(self, query_embedding: list[float], top_k: int, query_text: str | None = None) -> list[dict]:
        if not query_embedding or top_k <= 0:
            return []
        total = self.count()
        dense = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(max(top_k * 3, top_k), total),
            include=["documents", "metadatas", "distances"],
        )
        ids = dense.get("ids", [[]])[0]
        documents = dense.get("documents", [[]])[0]
        metadatas = dense.get("metadatas", [[]])[0]
        distances = dense.get("distances", [[]])[0]
        candidates = {
            item_id: {"document": document or "", "metadata": metadata or {}, "vector_distance": float(distance)}
            for item_id, document, metadata, distance in zip(ids, documents, metadatas, distances)
        }
        lexical_scores = {}
        if query_text:
            corpus = self._load_corpus()
            lexical_scores = self._bm25_scores(query_text, corpus)
            lexical_ids = sorted(lexical_scores, key=lexical_scores.get, reverse=True)[:top_k * 2]
            for item_id in lexical_ids:
                if item_id not in candidates:
                    item = corpus[item_id]
                    candidates[item_id] = {
                        "document": item["document"],
                        "metadata": item["metadata"],
                        "vector_distance": self._cosine_distance(query_embedding, item["embedding"]),
                    }
        results = []
        for item_id, item in candidates.items():
            raw_score = lexical_scores.get(item_id, 0.0)
            lexical_score = raw_score / (raw_score + 3.0) if raw_score else 0.0
            distance = max(0.0, item["vector_distance"] - min(0.04, lexical_score * 0.04))
            results.append({
                "document": item["document"], "metadata": item["metadata"],
                "distance": distance, "vector_distance": item["vector_distance"],
                "lexical_score": lexical_score,
            })
        return sorted(results, key=lambda item: item["distance"])[:top_k]
