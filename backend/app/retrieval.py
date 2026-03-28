from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Tuple

from .tokenizer import estimate_tokens

try:
    import faiss  # type: ignore
except ImportError:  # pragma: no cover
    faiss = None

try:
    import numpy as np  # type: ignore
except ImportError:  # pragma: no cover
    np = None

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None

try:
    from sentence_transformers import SentenceTransformer
except ImportError:  # pragma: no cover
    SentenceTransformer = None


@dataclass
class ChunkRecord:
    chunk_index: int
    content: str
    page_number: Optional[int]
    token_count: int
    embedding: list[float]


class EmbeddingProvider:
    def __init__(self, dimensions: int, model_path: Optional[Path] = None, require_local_model: bool = False) -> None:
        self.dimensions = dimensions
        self.model_path = model_path
        self.require_local_model = require_local_model
        self._model = None

    def ensure_ready(self) -> None:
        if self.require_local_model:
            if SentenceTransformer is None:
                raise RuntimeError(
                    "sentence-transformers is not installed, but REQUIRE_LOCAL_EMBEDDINGS is enabled."
                )
            if self.model_path is None or not self.model_path.exists():
                raise RuntimeError(
                    "Local embedding model assets were not found. "
                    f"Expected a sentence-transformers snapshot at: {self.model_path}"
                )

    def encode(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if SentenceTransformer is not None and self.model_path is not None and self.model_path.exists():
            if self._model is None:
                self._model = SentenceTransformer(str(self.model_path), local_files_only=True)
            embeddings = self._model.encode(texts, normalize_embeddings=True)
            return [vector.tolist() for vector in embeddings]
        if self.require_local_model:
            self.ensure_ready()
        return [self._hash_embedding(text) for text in texts]

    def _hash_embedding(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            for index in range(0, len(digest), 2):
                slot = digest[index] % self.dimensions
                vector[slot] += (digest[index + 1] / 255.0) - 0.5
        norm = _vector_norm(vector)
        if norm > 0:
            vector = [value / norm for value in vector]
        return vector


class VectorStore:
    def __init__(self, dimensions: int) -> None:
        self.dimensions = dimensions
        self._rows: list[dict] = []
        self._matrix: List[List[float]] = []
        self._index = None

    def load(self, rows: list[dict]) -> None:
        self._rows = rows
        if not rows:
            self._matrix = []
            self._index = None
            return
        self._matrix = [list(row["embedding"]) for row in rows]
        if faiss is not None and np is not None:
            matrix = np.asarray(self._matrix, dtype=np.float32)
            self._index = faiss.IndexFlatIP(self.dimensions)
            self._index.add(matrix)
        else:
            self._index = None

    def search(self, query_embedding: list[float], limit: int) -> list[dict]:
        if not self._rows:
            return []
        if self._index is not None and np is not None:
            query = np.asarray([query_embedding], dtype=np.float32)
            distances, indices = self._index.search(query, min(limit, len(self._rows)))
            found: list[dict] = []
            for score, index in zip(distances[0], indices[0], strict=False):
                if index < 0:
                    continue
                found.append({**self._rows[index], "score": float(score)})
            return found
        scored = [
            ({**row, "score": _dot_product(row["embedding"], query_embedding)})
            for row in self._rows
        ]
        scored.sort(key=lambda row: row["score"], reverse=True)
        return scored[:limit]


class DocumentProcessor:
    def __init__(self, embedding_provider: EmbeddingProvider, chunk_size: int, chunk_overlap: int) -> None:
        self.embedding_provider = embedding_provider
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def parse_file(self, path: Path, media_type: str) -> List[Tuple[str, Optional[int]]]:
        suffix = path.suffix.lower()
        if media_type == "application/pdf" or suffix == ".pdf":
            return self._parse_pdf(path)
        text = path.read_text(encoding="utf-8", errors="ignore")
        return [(text, None)]

    def build_chunks(self, pages: List[Tuple[str, Optional[int]]]) -> List[ChunkRecord]:
        raw_chunks: List[Tuple[str, Optional[int]]] = []
        for page_text, page_number in pages:
            normalized = " ".join(page_text.split())
            if not normalized:
                continue
            start = 0
            while start < len(normalized):
                end = min(len(normalized), start + self.chunk_size)
                raw_chunks.append((normalized[start:end], page_number))
                if end == len(normalized):
                    break
                start = max(0, end - self.chunk_overlap)
        embeddings = self.embedding_provider.encode([content for content, _ in raw_chunks])
        return [
            ChunkRecord(
                chunk_index=index,
                content=content,
                page_number=page_number,
                token_count=estimate_tokens(content),
                embedding=embeddings[index],
            )
            for index, (content, page_number) in enumerate(raw_chunks)
        ]

    def _parse_pdf(self, path: Path) -> List[Tuple[str, Optional[int]]]:
        if PdfReader is None:
            raise RuntimeError("pypdf is required to process PDF uploads")
        reader = PdfReader(str(path))
        parsed: List[Tuple[str, Optional[int]]] = []
        for index, page in enumerate(reader.pages, start=1):
            parsed.append((page.extract_text() or "", index))
        return parsed


def _dot_product(left: List[float], right: List[float]) -> float:
    return float(sum(a * b for a, b in zip(left, right)))


def _vector_norm(values: List[float]) -> float:
    return sum(value * value for value in values) ** 0.5
