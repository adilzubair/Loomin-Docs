from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class DocumentCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    initial_markdown: str = ""
    initial_json: dict[str, Any] = Field(default_factory=dict)
    initial_update_blob: str = ""


class DocumentResponse(BaseModel):
    id: int
    title: str
    markdown_content: str
    content_json: dict[str, Any]
    latest_update_blob: str = ""
    created_at: datetime
    updated_at: datetime


class DocumentVersionResponse(BaseModel):
    id: int
    document_id: int
    markdown_content: str
    content_json: dict[str, Any]
    source: str
    created_at: datetime


class DocumentSnapshotRequest(BaseModel):
    title: Optional[str] = None
    markdown_content: str
    content_json: dict[str, Any] = Field(default_factory=dict)
    latest_update_blob: Optional[str] = None
    source: Literal["autosave", "manual", "assistant"] = "autosave"


class AssetResponse(BaseModel):
    id: int
    filename: str
    media_type: str
    byte_size: int
    status: str
    created_at: datetime


class Citation(BaseModel):
    asset_id: int
    asset_name: str
    chunk_id: int
    page_number: Optional[int] = None
    snippet: str
    score: float


class AssistantRequest(BaseModel):
    document_id: int
    message: str
    model_key: str = "llama3"
    selected_text: Optional[str] = None


class AssistantActionRequest(BaseModel):
    document_id: int
    instruction: Literal["summarize"]
    selected_text: str = Field(min_length=1)
    model_key: str = "llama3"


class AssistantMetadata(BaseModel):
    request_id: str
    retrieval_ms: float
    generation_tps: float
    model_key: str
    document_tokens: int
    retrieved_tokens: int
    total_context_tokens: int
    context_window: int
    context_utilization: float


class AssistantResponse(BaseModel):
    message: str
    citations: list[Citation]
    metadata: AssistantMetadata
    applied_operation: Optional[dict[str, Any]] = None


class ModelProfileResponse(BaseModel):
    key: str
    display_name: str
    ollama_model: str
    aliases: list[str] = Field(default_factory=list)
    context_window: int
    completion_reserve: int
    available: bool = False
    resolved_model: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
