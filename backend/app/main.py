from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .collab import CollaborationHub
from .config import settings
from .db import Database
from .ollama import OllamaError
from .repository import Repository
from .schemas import (
    AssistantActionRequest,
    AssistantRequest,
    AssistantResponse,
    AssetResponse,
    DocumentCreateRequest,
    DocumentResponse,
    DocumentSnapshotRequest,
    DocumentVersionResponse,
    HealthResponse,
    ModelProfileResponse,
)
from .services import AppServices


database = Database(settings.database_path)
repository = Repository(database)
services: Optional[AppServices] = None
hub: Optional[CollaborationHub] = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global services, hub
    settings.ensure_directories()
    database.initialize()
    services = AppServices.create(settings, repository)
    hub = CollaborationHub(repository)
    yield


app = FastAPI(title="Loomin-Docs Backend", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_services() -> AppServices:
    if services is None:
        raise RuntimeError("Services are not initialized")
    return services


def get_hub() -> CollaborationHub:
    if hub is None:
        raise RuntimeError("Collaboration hub is not initialized")
    return hub


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post("/api/documents", response_model=DocumentResponse)
async def create_document(request: DocumentCreateRequest) -> DocumentResponse:
    record = repository.create_document(request.title, request.initial_markdown, request.initial_json)
    return DocumentResponse(
        id=record.id,
        title=record.title,
        markdown_content=record.markdown_content,
        content_json=record.content_json,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@app.get("/api/documents/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: int) -> DocumentResponse:
    try:
        record = repository.get_document(document_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return DocumentResponse(
        id=record.id,
        title=record.title,
        markdown_content=record.markdown_content,
        content_json=record.content_json,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@app.post("/api/documents/{document_id}/snapshot", response_model=DocumentResponse)
async def save_document_snapshot(document_id: int, request: DocumentSnapshotRequest) -> DocumentResponse:
    try:
        record = repository.save_snapshot(
            document_id=document_id,
            title=request.title,
            markdown_content=request.markdown_content,
            content_json=request.content_json,
            source=request.source,
        )
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return DocumentResponse(
        id=record.id,
        title=record.title,
        markdown_content=record.markdown_content,
        content_json=record.content_json,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@app.get("/api/documents/{document_id}/versions", response_model=list[DocumentVersionResponse])
async def list_document_versions(document_id: int) -> list[DocumentVersionResponse]:
    versions = repository.list_versions(document_id)
    return [DocumentVersionResponse(**version) for version in versions]


@app.get("/api/models", response_model=list[ModelProfileResponse])
async def list_models() -> list[ModelProfileResponse]:
    rows = await get_services().list_model_profiles()
    return [ModelProfileResponse(**row) for row in rows]


@app.get("/api/assets", response_model=list[AssetResponse])
async def list_assets() -> list[AssetResponse]:
    rows = repository.list_assets()
    return [AssetResponse(**row) for row in rows]


@app.post("/api/assets/upload", response_model=AssetResponse)
async def upload_asset(file: UploadFile = File(...)) -> AssetResponse:
    if file.filename is None:
        raise HTTPException(status_code=400, detail="Missing filename")
    suffix = file.filename.lower().rsplit(".", 1)[-1]
    if suffix not in {"pdf", "md", "txt"}:
        raise HTTPException(status_code=400, detail="Unsupported file type")
    asset = await get_services().ingest_asset(
        filename=file.filename,
        media_type=file.content_type or "text/plain",
        content=await file.read(),
    )
    return AssetResponse(**asset)


@app.post("/api/assets/{asset_id}/reindex", response_model=AssetResponse)
async def reindex_asset(asset_id: int) -> AssetResponse:
    try:
        asset = get_services().reindex_asset(asset_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return AssetResponse(**asset)


@app.delete("/api/assets/{asset_id}")
async def delete_asset(asset_id: int) -> dict[str, str]:
    get_services().delete_asset(asset_id)
    return {"status": "deleted"}


@app.post("/api/assistant/chat", response_model=AssistantResponse)
async def assistant_chat(request: AssistantRequest) -> AssistantResponse:
    try:
        payload = await get_services().chat(
            document_id=request.document_id,
            message=request.message,
            model_key=request.model_key,
            selected_text=request.selected_text,
        )
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except OllamaError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return AssistantResponse(**payload)


@app.post("/api/assistant/selection-action", response_model=AssistantResponse)
async def assistant_selection_action(request: AssistantActionRequest) -> AssistantResponse:
    instruction = "Summarize the selected text." if request.instruction == "summarize" else "Improve the selected text for clarity and professionalism."
    try:
        payload = await get_services().chat(
            document_id=request.document_id,
            message=instruction,
            model_key=request.model_key,
            selected_text=request.selected_text,
            instruction=request.instruction,
        )
    except OllamaError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return AssistantResponse(**payload)


@app.websocket("/ws/documents/{document_id}")
async def document_socket(websocket: WebSocket, document_id: int) -> None:
    room = await get_hub().connect(document_id, websocket)
    if room.latest_snapshot is not None:
        try:
            await websocket.send_json(room.latest_snapshot)
        except WebSocketDisconnect:
            await get_hub().disconnect(document_id, websocket)
            return
    try:
        while True:
            payload = await websocket.receive_json()
            await get_hub().publish(document_id, websocket, payload)
    except WebSocketDisconnect:
        await get_hub().disconnect(document_id, websocket)
