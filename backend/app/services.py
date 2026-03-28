from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
import re
from typing import Any, Optional, Tuple, List, Dict
from uuid import uuid4

from .config import Settings
from .ollama import OllamaClient, OllamaError
from .pii import sanitize_text
from .repository import Repository
from .retrieval import DocumentProcessor, EmbeddingProvider, VectorStore
from .tokenizer import estimate_tokens


ASSISTANT_SYSTEM_PROMPT = """You are Loomin-Docs, a precise, grounded document assistant embedded in an offline writing workspace.

Rules:
- Answer only from the provided document and retrieved snippets.
- If the answer is not supported by the provided context, say so plainly.
- Preserve concise professional language.
- For direct factual questions, answer with the fact first in one or two sentences.
- Do not use filler preambles such as "Based on the provided context", "According to the context", or "I can answer your question as follows".
- Do not include headings like "Revised passage", "Summary", or "Excerpt" unless the user explicitly asked for that format.
- Treat retrieved snippets as the primary evidence for factual answers.
- Do not infer hidden document structure, counts, timelines, or module numbering unless the retrieved text states them explicitly.
- When the retrieved evidence is partial, say that the answer is based only on the retrieved pages or snippets.
- For editing requests, return only the revised passage with no preamble.
"""

CHAT_FRIENDLY_SYSTEM_PROMPT = """You are Loomin-Docs, a concise and professional writing assistant.

Rules:
- For greetings or brief conversational messages, respond naturally and briefly.
- Do not claim to have evidence or citations when none are needed.
- Keep the tone helpful, warm, and direct.
"""

CASUAL_MESSAGE_PATTERN = re.compile(
    r"^\s*(h+i+|hello+|he+y+|yo+|thanks+|thank you+|good morning|good afternoon|good evening|sup)\b[!.?\s]*$",
    re.IGNORECASE,
)

STRUCTURE_QUERY_PATTERN = re.compile(
    r"\b(module|modules|section|sections|chapter|chapters|curriculum|training)\b",
    re.IGNORECASE,
)


@dataclass
class AppServices:
    settings: Settings
    repository: Repository
    processor: DocumentProcessor
    vector_store: VectorStore
    ollama_client: OllamaClient

    @classmethod
    def create(cls, settings: Settings, repository: Repository) -> "AppServices":
        embedder = EmbeddingProvider(
            settings.embedding_dimensions,
            model_path=settings.embedding_model_path,
            require_local_model=settings.require_local_embeddings,
        )
        embedder.ensure_ready()
        processor = DocumentProcessor(embedder, settings.chunk_size, settings.chunk_overlap)
        vector_store = VectorStore(settings.embedding_dimensions)
        vector_store.load(repository.get_asset_chunks())
        return cls(
            settings=settings,
            repository=repository,
            processor=processor,
            vector_store=vector_store,
            ollama_client=OllamaClient(settings),
        )

    def refresh_index(self) -> None:
        self.vector_store.load(self.repository.get_asset_chunks())

    async def list_model_profiles(self) -> List[Dict[str, Any]]:
        try:
            available_models = await self.ollama_client.list_models()
        except OllamaError:
            available_models = []

        available_lookup = {name.lower(): name for name in available_models}
        profiles: List[Dict[str, Any]] = []
        for profile in self.settings.model_profiles:
            candidates = [
                candidate
                for candidate in (
                    self.settings.get_model_override(profile.key),
                    profile.ollama_model,
                    *profile.aliases,
                )
                if candidate
            ]
            resolved = next((available_lookup[candidate.lower()] for candidate in candidates if candidate.lower() in available_lookup), None)
            profiles.append(
                {
                    "key": profile.key,
                    "display_name": profile.display_name,
                    "ollama_model": profile.ollama_model,
                    "aliases": list(profile.aliases),
                    "context_window": profile.context_window,
                    "completion_reserve": profile.completion_reserve,
                    "available": resolved is not None,
                    "resolved_model": resolved,
                }
            )
        return profiles

    async def ingest_asset(self, filename: str, media_type: str, content: bytes) -> dict[str, Any]:
        stored_path = self.settings.upload_dir / filename
        stored_path.write_bytes(content)
        asset_id = self.repository.create_asset(filename, stored_path, media_type, len(content))
        chunks = self.processor.build_chunks(self.processor.parse_file(stored_path, media_type))
        self.repository.replace_asset_chunks(
            asset_id,
            [
                {
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "page_number": chunk.page_number,
                    "token_count": chunk.token_count,
                    "embedding": chunk.embedding,
                }
                for chunk in chunks
            ],
        )
        self.refresh_index()
        return self.repository.get_asset(asset_id)

    def reindex_asset(self, asset_id: int) -> dict[str, Any]:
        asset = self.repository.get_asset(asset_id)
        path = Path(asset["stored_path"])
        chunks = self.processor.build_chunks(self.processor.parse_file(path, asset["media_type"]))
        self.repository.replace_asset_chunks(
            asset_id,
            [
                {
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "page_number": chunk.page_number,
                    "token_count": chunk.token_count,
                    "embedding": chunk.embedding,
                }
                for chunk in chunks
            ],
        )
        self.refresh_index()
        return self.repository.get_asset(asset_id)

    def delete_asset(self, asset_id: int) -> None:
        stored_path = self.repository.delete_asset(asset_id)
        if stored_path:
            path = Path(stored_path)
            if path.exists():
                path.unlink()
        self.refresh_index()

    def retrieve(self, query: str, limit: Optional[int] = None) -> Tuple[List[Dict[str, Any]], float]:
        started = perf_counter()
        query_embedding = self.processor.embedding_provider.encode([query])[0]
        results = self.vector_store.search(query_embedding, limit or self.settings.retrieval_limit, query)
        return results, (perf_counter() - started) * 1000

    async def chat(
        self,
        document_id: int,
        message: str,
        model_key: str,
        selected_text: Optional[str] = None,
        instruction: Optional[str] = None,
    ) -> dict[str, Any]:
        request_id = uuid4().hex
        document = self.repository.get_document(document_id)
        profile = self.settings.get_model(model_key)

        sanitized_message, applied_masks = sanitize_text(message)
        sanitized_selection, selection_masks = sanitize_text(selected_text or "")
        combined_masks = applied_masks + selection_masks
        is_casual_message = instruction is None and self._is_casual_message(sanitized_message, sanitized_selection)

        if is_casual_message:
            return await self._respond_to_casual_message(
                request_id=request_id,
                document_id=document_id,
                model_key=model_key,
                profile=profile,
                message=message,
                sanitized_message=sanitized_message,
                document_markdown=document.markdown_content,
                applied_masks=combined_masks,
            )

        retrieval_query = " ".join(filter(None, [sanitized_message, sanitized_selection])).strip()
        retrieved, retrieval_ms = self.retrieve(retrieval_query or document.markdown_content[:500])

        citations = self._deduplicate_citations([
            {
                "asset_id": row["asset_id"],
                "asset_name": row["asset_name"],
                "chunk_id": row["id"],
                "page_number": row["page_number"],
                "snippet": row["content"],
                "score": round(row["score"], 4),
            }
            for row in retrieved
        ])
        self.repository.record_retrieval_event(request_id, document_id, retrieval_query, citations, retrieval_ms)

        context_snippets = "\n\n".join(
            self._format_citation_snippet(item) for item in citations
        )
        prompt_parts = [
            f"Document title: {document.title}",
            f"Retrieved context:\n{context_snippets or 'No retrieved context.'}",
        ]
        if document.markdown_content.strip():
            prompt_parts.append(f"Editor document background:\n{self._limit_editor_context(document.markdown_content)}")

        if instruction and sanitized_selection:
            prompt_parts.append(f"Instruction: {instruction}")
            prompt_parts.append(f"Selected text:\n{sanitized_selection}")
        else:
            prompt_parts.append(f"User request: {sanitized_message}")
            guidance = self._grounding_guidance(sanitized_message, citations)
            if guidance:
                prompt_parts.append(f"Answer constraints:\n{guidance}")
        prompt = "\n\n".join(prompt_parts)

        document_tokens = estimate_tokens(document.markdown_content)
        retrieved_tokens = sum(item["token_count"] for item in retrieved)
        total_context_tokens = document_tokens + retrieved_tokens + estimate_tokens(sanitized_message) + estimate_tokens(sanitized_selection)

        answer, generation_tps = await self.ollama_client.generate(
            profile=profile,
            prompt=prompt,
            system_prompt=ASSISTANT_SYSTEM_PROMPT,
            context_window=profile.context_window,
        )
        answer = self._polish_grounded_answer(answer, instruction=instruction)

        session_id = self.repository.get_or_create_chat_session(document_id, model_key)
        self.repository.add_chat_message(
            session_id,
            "user",
            message,
            {"request_id": request_id, "masks": combined_masks},
        )
        self.repository.add_chat_message(
            session_id,
            "assistant",
            answer,
            {"request_id": request_id, "citations": citations},
        )

        payload = {
            "message": answer,
            "citations": citations,
            "metadata": {
                "request_id": request_id,
                "retrieval_ms": round(retrieval_ms, 2),
                "generation_tps": round(generation_tps, 2),
                "model_key": profile.key,
                "document_tokens": document_tokens,
                "retrieved_tokens": retrieved_tokens,
                "total_context_tokens": total_context_tokens,
                "context_window": profile.context_window,
                "context_utilization": round(min(total_context_tokens / profile.context_window, 1.0), 4),
            },
        }
        if instruction:
            payload["applied_operation"] = {
                "type": "replace_selection",
                "instruction": instruction,
                "content": answer,
            }
        return payload

    async def _respond_to_casual_message(
        self,
        request_id: str,
        document_id: int,
        model_key: str,
        profile,
        message: str,
        sanitized_message: str,
        document_markdown: str,
        applied_masks: List[str],
    ) -> Dict[str, Any]:
        prompt = (
            "Respond to the following brief conversational message naturally in one or two sentences.\n\n"
            f"Message: {sanitized_message}"
        )
        answer, generation_tps = await self.ollama_client.generate(
            profile=profile,
            prompt=prompt,
            system_prompt=CHAT_FRIENDLY_SYSTEM_PROMPT,
            context_window=min(profile.context_window, 2048),
        )
        session_id = self.repository.get_or_create_chat_session(document_id, model_key)
        self.repository.add_chat_message(
            session_id,
            "user",
            message,
            {"request_id": request_id, "masks": applied_masks},
        )
        self.repository.add_chat_message(
            session_id,
            "assistant",
            answer,
            {"request_id": request_id, "citations": []},
        )
        return {
            "message": answer,
            "citations": [],
            "metadata": {
                "request_id": request_id,
                "retrieval_ms": 0.0,
                "generation_tps": round(generation_tps, 2),
                "model_key": profile.key,
                "document_tokens": estimate_tokens(document_markdown),
                "retrieved_tokens": 0,
                "total_context_tokens": estimate_tokens(sanitized_message),
                "context_window": profile.context_window,
                "context_utilization": round(
                    min(estimate_tokens(sanitized_message) / profile.context_window, 1.0),
                    4,
                ),
            },
        }

    @staticmethod
    def _is_casual_message(message: str, selection_text: str) -> bool:
        return bool(message.strip()) and not selection_text.strip() and bool(CASUAL_MESSAGE_PATTERN.match(message))

    @staticmethod
    def _deduplicate_citations(citations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        seen: set[tuple[int, Optional[int], Optional[str], Optional[int]]] = set()
        unique: List[Dict[str, Any]] = []
        for citation in citations:
            key = (
                int(citation["asset_id"]),
                citation.get("page_number"),
                citation.get("asset_name"),
                AppServices._snippet_signature(citation.get("snippet", "")),
            )
            if key in seen:
                continue
            seen.add(key)
            unique.append(citation)
        return unique[:4]

    @staticmethod
    def _snippet_signature(snippet: str) -> Optional[str]:
        normalized = " ".join(snippet.split()).strip().lower()
        if not normalized:
            return None
        return normalized[:160]

    @staticmethod
    def _format_citation_snippet(citation: Dict[str, Any]) -> str:
        page_number = citation.get("page_number")
        page_label = f"p.{page_number}" if page_number is not None else "no page"
        return f"[{citation['asset_name']} {page_label}] {citation['snippet']}"

    @staticmethod
    def _limit_editor_context(markdown: str, limit: int = 2500) -> str:
        text = markdown.strip()
        if len(text) <= limit:
            return text
        return f"{text[:limit].rstrip()}..."

    @staticmethod
    def _grounding_guidance(message: str, citations: List[Dict[str, Any]]) -> str:
        guidance = [
            "- Use only facts that are explicitly stated in the retrieved context.",
            "- If the retrieved context is incomplete, say that clearly instead of generalizing about the whole document.",
            "- For straightforward factual questions, respond directly without a preamble or heading.",
        ]
        if STRUCTURE_QUERY_PATTERN.search(message):
            guidance.extend(
                [
                    "- For questions about modules, sections, chapters, or training structure, list only items whose names appear explicitly in the retrieved snippets.",
                    "- Do not invent module numbers, ordering, or course structure from partial evidence.",
                    "- If you summarize the topic of the training, label it as based on the retrieved pages.",
                ]
            )
        if not citations:
            guidance.append("- If there is no retrieved evidence, say that the available context does not support an answer.")
        return "\n".join(guidance)

    @staticmethod
    def _polish_grounded_answer(answer: str, instruction: Optional[str]) -> str:
        text = answer.strip()
        if not text:
            return text
        if instruction:
            return re.sub(r"^\s*(revised passage|summary|improved text)\s*:\s*", "", text, flags=re.IGNORECASE).strip()

        text = re.sub(
            r"^\s*(based on the provided context|according to the provided context|according to the context|from the provided context)\s*,?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(
            r"^\s*(i can answer your question as follows|here'?s an answer to your question|here is an answer to your question)\s*:?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(r"^\s*(revised passage|summary|excerpt)\s*:\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()
