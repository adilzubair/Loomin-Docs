from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
import re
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


SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")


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

    def search(self, query_embedding: list[float], limit: int, query_text: str = "") -> list[dict]:
        if not self._rows:
            return []
        semantic_scores = self._semantic_scores(query_embedding, limit)
        if not query_text.strip():
            scored = [{**row, "score": semantic_scores[index]} for index, row in enumerate(self._rows)]
            scored.sort(key=lambda row: row["score"], reverse=True)
            return scored[:limit]

        query_tokens = _query_tokens(query_text)
        query_lower = query_text.strip().lower()
        asset_boosts = self._asset_boosts(query_tokens)
        scored = []
        for index, row in enumerate(self._rows):
            lexical_score = _lexical_overlap(query_tokens, row["content"])
            filename_score = _lexical_overlap(query_tokens, row["asset_name"])
            phrase_score = _phrase_match(query_lower, row["content"])
            domain_score = _domain_relevance(query_tokens, row["content"])
            score = (
                semantic_scores[index] * 0.40
                + lexical_score * 0.20
                + filename_score * 0.05
                + asset_boosts.get(int(row["asset_id"]), 0.0) * 0.10
                + phrase_score * 0.15
                + domain_score * 0.10
            )
            scored.append({**row, "score": score})
        scored.sort(key=lambda row: row["score"], reverse=True)
        return scored[:limit]

    def _semantic_scores(self, query_embedding: list[float], limit: int = 0) -> list[float]:
        if self._index is not None and np is not None:
            query = np.asarray([query_embedding], dtype=np.float32)
            distances, indices = self._index.search(query, len(self._rows))
            scores = [0.0] * len(self._rows)
            for score, index in zip(distances[0], indices[0], strict=False):
                if index < 0:
                    continue
                scores[index] = float(score)
            return scores
        return [_dot_product(row["embedding"], query_embedding) for row in self._rows]

    def _asset_boosts(self, query_tokens: set[str]) -> dict[int, float]:
        boosts: dict[int, float] = {}
        for row in self._rows:
            asset_id = int(row["asset_id"])
            row_score = max(
                _lexical_overlap(query_tokens, row["content"]),
                _lexical_overlap(query_tokens, row["asset_name"]),
            )
            boosts[asset_id] = max(boosts.get(asset_id, 0.0), row_score)
        return boosts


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
            # Sentence-aware chunking: split on sentence boundaries first
            sentences = SENTENCE_BOUNDARY.split(normalized)
            current_chunk = ""
            for sentence in sentences:
                candidate = f"{current_chunk} {sentence}".strip() if current_chunk else sentence
                if len(candidate) <= self.chunk_size:
                    current_chunk = candidate
                else:
                    # Flush current chunk if it has content
                    if current_chunk:
                        raw_chunks.append((current_chunk, page_number))
                    # Handle sentences that exceed chunk_size on their own
                    if len(sentence) > self.chunk_size:
                        start = 0
                        while start < len(sentence):
                            end = min(len(sentence), start + self.chunk_size)
                            raw_chunks.append((sentence[start:end], page_number))
                            if end == len(sentence):
                                break
                            start = max(0, end - self.chunk_overlap)
                        current_chunk = ""
                    else:
                        current_chunk = sentence
            if current_chunk:
                raw_chunks.append((current_chunk, page_number))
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


TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
EDUCATION_HINTS = {"university", "college", "education", "degree", "study", "studied", "attend", "attended"}
EDUCATION_EXPANSIONS = {"education", "college", "university", "degree", "bachelor", "master", "school", "attended"}
STOPWORDS = {
    "a",
    "an",
    "are",
    "did",
    "do",
    "does",
    "for",
    "in",
    "is",
    "of",
    "on",
    "the",
    "to",
    "what",
    "which",
    "who",
}


def _query_tokens(query_text: str) -> set[str]:
    tokens = {token for token in TOKEN_PATTERN.findall(query_text.lower()) if token not in STOPWORDS}
    if tokens & EDUCATION_HINTS:
        tokens |= EDUCATION_EXPANSIONS
    return tokens


def _lexical_overlap(query_tokens: set[str], text: str) -> float:
    if not query_tokens or not text.strip():
        return 0.0
    text_tokens = set(TOKEN_PATTERN.findall(text.lower()))
    if not text_tokens:
        return 0.0
    overlap = query_tokens & text_tokens
    if not overlap:
        return 0.0
    return len(overlap) / len(query_tokens)


def _phrase_match(query_lower: str, text: str) -> float:
    """Boost score when the exact multi-word query phrase appears contiguously in the text."""
    words = query_lower.split()
    if len(words) < 2:
        return 0.0
    text_lower = text.lower()
    if query_lower in text_lower:
        return 1.0
    # Check for longest contiguous sub-phrase match
    best_ratio = 0.0
    for length in range(len(words), 1, -1):
        for start in range(len(words) - length + 1):
            phrase = " ".join(words[start : start + length])
            if phrase in text_lower:
                ratio = length / len(words)
                best_ratio = max(best_ratio, ratio)
        if best_ratio > 0:
            break
    return best_ratio


def _domain_relevance(query_tokens: set[str], text: str) -> float:
    text_tokens = set(TOKEN_PATTERN.findall(text.lower()))
    if query_tokens & EDUCATION_HINTS:
        overlap = EDUCATION_EXPANSIONS & text_tokens
        if overlap:
            return len(overlap) / len(EDUCATION_EXPANSIONS)
    return 0.0
