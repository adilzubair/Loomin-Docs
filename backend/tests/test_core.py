from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.db import Database
from app.pii import sanitize_text
from app.repository import Repository
from app.retrieval import DocumentProcessor, EmbeddingProvider, VectorStore
from app.services import AppServices
from app.tokenizer import estimate_tokens


class SanitizerTests(unittest.TestCase):
    def test_masks_sensitive_patterns(self) -> None:
        masked, replacements = sanitize_text("Card 4111 1111 1111 1111 and SSN 123-45-6789")
        self.assertIn("[MASKED_CARD]", masked)
        self.assertIn("[MASKED_SSN]", masked)
        self.assertEqual(replacements, ["[MASKED_SSN]", "[MASKED_CARD]"])


class TokenizerTests(unittest.TestCase):
    def test_estimate_tokens_returns_positive_count(self) -> None:
        self.assertGreater(estimate_tokens("Loomin Docs test sentence."), 0)


class RepositoryTests(unittest.TestCase):
    def test_document_round_trip_and_versions(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            database = Database(Path(tmpdir) / "app.db")
            database.initialize()
            repository = Repository(database)

            record = repository.create_document("Draft", "Hello", {"type": "doc"})
            updated = repository.save_snapshot(record.id, "Hello world", {"type": "doc"}, "autosave")
            versions = repository.list_versions(record.id)

            self.assertEqual(updated.markdown_content, "Hello world")
            self.assertGreaterEqual(len(versions), 2)


class RetrievalTests(unittest.TestCase):
    def test_chunking_and_vector_search(self) -> None:
        processor = DocumentProcessor(EmbeddingProvider(64), chunk_size=40, chunk_overlap=5)
        chunks = processor.build_chunks(
            [("Alpha project requirements are stored here. Beta notes are separate.", None)]
        )
        store = VectorStore(64)
        store.load(
            [
                {
                    "id": index,
                    "asset_id": 1,
                    "asset_name": "notes.txt",
                    "embedding": chunk.embedding,
                    "token_count": chunk.token_count,
                    "content": chunk.content,
                    "page_number": chunk.page_number,
                }
                for index, chunk in enumerate(chunks)
            ]
        )

        query_embedding = processor.embedding_provider.encode(["requirements"])[0]
        matches = store.search(query_embedding, 2)

        self.assertTrue(matches)
        self.assertTrue(any("requirements" in match["content"].lower() for match in matches))

    def test_strict_local_embedding_mode_requires_snapshot_path(self) -> None:
        provider = EmbeddingProvider(
            64,
            model_path=Path("/tmp/loomin-missing-embedding-model"),
            require_local_model=True,
        )

        with self.assertRaises(RuntimeError):
            provider.ensure_ready()

    def test_hybrid_search_boosts_education_chunk_for_university_query(self) -> None:
        store = VectorStore(2)
        store.load(
            [
                {
                    "id": 1,
                    "asset_id": 1,
                    "asset_name": "AI Training.pdf",
                    "embedding": [1.0, 0.0],
                    "token_count": 5,
                    "content": "Artificial intelligence training overview and course modules.",
                    "page_number": 16,
                },
                {
                    "id": 2,
                    "asset_id": 2,
                    "asset_name": "CVMuhamedAdilEdavanaValappil.pdf",
                    "embedding": [0.7, 0.3],
                    "token_count": 8,
                    "content": "Education Saintgits College of Engineering Bachelor of Technology in Computer Science.",
                    "page_number": 2,
                },
            ]
        )

        matches = store.search([1.0, 0.0], 2, "what university did adil attend")

        self.assertEqual(matches[0]["asset_name"], "CVMuhamedAdilEdavanaValappil.pdf")
        self.assertIn("Saintgits College", matches[0]["content"])


class ServiceBehaviorTests(unittest.TestCase):
    def test_casual_message_detection(self) -> None:
        self.assertTrue(AppServices._is_casual_message("hello", ""))
        self.assertTrue(AppServices._is_casual_message("hii", ""))
        self.assertTrue(AppServices._is_casual_message("heyy!!", ""))
        self.assertTrue(AppServices._is_casual_message("Thanks!", ""))
        self.assertFalse(AppServices._is_casual_message("Summarize this", "selected text"))
        self.assertFalse(AppServices._is_casual_message("What does the document say about Redis?", ""))

    def test_citation_deduplication(self) -> None:
        citations = [
            {"asset_id": 1, "chunk_id": 10, "page_number": 1, "asset_name": "a.pdf", "snippet": "one", "score": 0.9},
            {"asset_id": 1, "chunk_id": 10, "page_number": 1, "asset_name": "a.pdf", "snippet": "one", "score": 0.8},
            {"asset_id": 1, "chunk_id": 11, "page_number": 2, "asset_name": "a.pdf", "snippet": "two", "score": 0.7},
        ]

        unique = AppServices._deduplicate_citations(citations)

        self.assertEqual(len(unique), 2)

    def test_citation_deduplication_collapses_same_page_duplicates(self) -> None:
        citations = [
            {"asset_id": 1, "chunk_id": 10, "page_number": 2, "asset_name": "cv.pdf", "snippet": "Education Saintgits College", "score": 0.9},
            {"asset_id": 1, "chunk_id": 11, "page_number": 2, "asset_name": "cv.pdf", "snippet": "Education   Saintgits   College", "score": 0.85},
            {"asset_id": 1, "chunk_id": 12, "page_number": 1, "asset_name": "cv.pdf", "snippet": "Experience section", "score": 0.5},
        ]

        unique = AppServices._deduplicate_citations(citations)

        self.assertEqual(len(unique), 2)
        self.assertEqual(unique[0]["page_number"], 2)

    def test_grounding_guidance_adds_structure_constraints_for_module_queries(self) -> None:
        guidance = AppServices._grounding_guidance(
            "What are the main modules in the training?",
            [{"asset_id": 1, "chunk_id": 10, "page_number": 2, "asset_name": "a.pdf", "snippet": "Module 1"}],
        )

        self.assertIn("list only items whose names appear explicitly", guidance)
        self.assertIn("Do not invent module numbers", guidance)

    def test_grounding_guidance_handles_missing_citations(self) -> None:
        guidance = AppServices._grounding_guidance("What is this document about?", [])

        self.assertIn("there is no retrieved evidence", guidance.lower())

    def test_polish_grounded_answer_removes_preamble(self) -> None:
        answer = AppServices._polish_grounded_answer(
            "Based on the provided context, I can answer your question as follows:\n\nSaintgits College of Engineering.",
            instruction=None,
        )

        self.assertEqual(answer, "Saintgits College of Engineering.")

    def test_polish_grounded_answer_strips_editing_heading(self) -> None:
        answer = AppServices._polish_grounded_answer("Revised passage: Saintgits College of Engineering", instruction="summarize")

        self.assertEqual(answer, "Saintgits College of Engineering")


if __name__ == "__main__":
    unittest.main()
