from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from .db import Database, from_json, to_json, utc_now


@dataclass
class DocumentRecord:
    id: int
    title: str
    markdown_content: str
    content_json: dict
    latest_update_blob: str
    created_at: datetime
    updated_at: datetime


class Repository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create_document(self, title: str, markdown_content: str, content_json: dict, initial_update_blob: str = "") -> DocumentRecord:
        now = utc_now()
        with self.db.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO documents (title, markdown_content, content_json, latest_update_blob, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (title, markdown_content, to_json(content_json), initial_update_blob, now, now),
            )
            document_id = int(cursor.lastrowid)
            self._insert_version(connection, document_id, markdown_content, content_json, "manual")
        return self.get_document(document_id)

    def get_document(self, document_id: int) -> DocumentRecord:
        with self.db.connect() as connection:
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ?",
                (document_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Document {document_id} not found")
        return self._document_from_row(row)

    def list_versions(self, document_id: int) -> list[dict]:
        with self.db.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, document_id, markdown_content, content_json, source, created_at
                FROM document_versions
                WHERE document_id = ?
                ORDER BY id DESC
                """,
                (document_id,),
            ).fetchall()
        return [
            {
                "id": row["id"],
                "document_id": row["document_id"],
                "markdown_content": row["markdown_content"],
                "content_json": from_json(row["content_json"]),
                "source": row["source"],
                "created_at": datetime.fromisoformat(row["created_at"]),
            }
            for row in rows
        ]

    def save_snapshot(
        self,
        document_id: int,
        markdown_content: str,
        content_json: dict,
        source: str,
        title: Optional[str] = None,
        latest_update_blob: Optional[str] = None,
    ) -> DocumentRecord:
        now = utc_now()
        with self.db.connect() as connection:
            existing = connection.execute(
                "SELECT title, latest_update_blob FROM documents WHERE id = ?",
                (document_id,),
            ).fetchone()
            if existing is None:
                raise KeyError(f"Document {document_id} not found")
            resolved_title = title or existing["title"]
            update_blob = latest_update_blob if latest_update_blob is not None else existing["latest_update_blob"]
            connection.execute(
                """
                UPDATE documents
                SET title = ?, markdown_content = ?, content_json = ?, latest_update_blob = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    resolved_title,
                    markdown_content,
                    to_json(content_json),
                    update_blob,
                    now,
                    document_id,
                ),
            )
            self._insert_version(connection, document_id, markdown_content, content_json, source)
        return self.get_document(document_id)

    def update_latest_blob(self, document_id: int, update_blob: str) -> None:
        with self.db.connect() as connection:
            connection.execute(
                "UPDATE documents SET latest_update_blob = ?, updated_at = ? WHERE id = ?",
                (update_blob, utc_now(), document_id),
            )

    def list_assets(self) -> list[dict]:
        with self.db.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM assets ORDER BY id DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def create_asset(self, filename: str, stored_path: Path, media_type: str, byte_size: int) -> int:
        with self.db.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO assets (filename, stored_path, media_type, byte_size, status, created_at)
                VALUES (?, ?, ?, ?, 'indexed', ?)
                """,
                (filename, str(stored_path), media_type, byte_size, utc_now()),
            )
            return int(cursor.lastrowid)

    def replace_asset_chunks(self, asset_id: int, chunks: list[dict]) -> None:
        with self.db.connect() as connection:
            connection.execute("DELETE FROM asset_chunks WHERE asset_id = ?", (asset_id,))
            connection.executemany(
                """
                INSERT INTO asset_chunks (asset_id, chunk_index, page_number, content, embedding_json, token_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        asset_id,
                        chunk["chunk_index"],
                        chunk.get("page_number"),
                        chunk["content"],
                        to_json(chunk["embedding"]),
                        chunk["token_count"],
                        utc_now(),
                    )
                    for chunk in chunks
                ],
            )

    def delete_asset(self, asset_id: int) -> Optional[str]:
        with self.db.connect() as connection:
            row = connection.execute(
                "SELECT stored_path FROM assets WHERE id = ?",
                (asset_id,),
            ).fetchone()
            if row is None:
                return None
            connection.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
        return row["stored_path"]

    def get_asset(self, asset_id: int) -> dict:
        with self.db.connect() as connection:
            row = connection.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        if row is None:
            raise KeyError(f"Asset {asset_id} not found")
        return dict(row)

    def get_asset_chunks(self) -> list[dict]:
        with self.db.connect() as connection:
            rows = connection.execute(
                """
                SELECT asset_chunks.*, assets.filename
                FROM asset_chunks
                JOIN assets ON assets.id = asset_chunks.asset_id
                ORDER BY asset_id, chunk_index
                """
            ).fetchall()
        return [
            {
                "id": row["id"],
                "asset_id": row["asset_id"],
                "asset_name": row["filename"],
                "chunk_index": row["chunk_index"],
                "page_number": row["page_number"],
                "content": row["content"],
                "embedding": from_json(row["embedding_json"]),
                "token_count": row["token_count"],
            }
            for row in rows
        ]

    def get_or_create_chat_session(self, document_id: int, model_key: str) -> int:
        with self.db.connect() as connection:
            row = connection.execute(
                """
                SELECT id FROM chat_sessions
                WHERE document_id = ? AND model_key = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (document_id, model_key),
            ).fetchone()
            if row is not None:
                session_id = int(row["id"])
                connection.execute(
                    "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                    (utc_now(), session_id),
                )
                return session_id
            cursor = connection.execute(
                """
                INSERT INTO chat_sessions (document_id, model_key, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (document_id, model_key, utc_now(), utc_now()),
            )
            return int(cursor.lastrowid)

    def add_chat_message(self, session_id: int, role: str, content: str, metadata: dict) -> None:
        with self.db.connect() as connection:
            connection.execute(
                """
                INSERT INTO chat_messages (session_id, role, content, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, role, content, to_json(metadata), utc_now()),
            )
            connection.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                (utc_now(), session_id),
            )

    def record_retrieval_event(
        self,
        request_id: str,
        document_id: int,
        query_text: str,
        citations_json: list[dict],
        retrieval_ms: float,
    ) -> None:
        with self.db.connect() as connection:
            connection.execute(
                """
                INSERT INTO retrieval_events (request_id, document_id, query_text, citations_json, retrieval_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (request_id, document_id, query_text, to_json(citations_json), retrieval_ms, utc_now()),
            )

    def _insert_version(self, connection, document_id: int, markdown_content: str, content_json: dict, source: str) -> None:
        connection.execute(
            """
            INSERT INTO document_versions (document_id, markdown_content, content_json, source, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (document_id, markdown_content, to_json(content_json), source, utc_now()),
        )

    @staticmethod
    def _document_from_row(row) -> DocumentRecord:
        return DocumentRecord(
            id=row["id"],
            title=row["title"],
            markdown_content=row["markdown_content"],
            content_json=from_json(row["content_json"]),
            latest_update_blob=row["latest_update_blob"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
