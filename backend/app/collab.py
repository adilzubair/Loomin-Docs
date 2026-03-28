from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional

from fastapi import WebSocket, WebSocketDisconnect

from .repository import Repository


@dataclass
class RoomState:
    peers: set[WebSocket] = field(default_factory=set)
    latest_snapshot: Optional[dict] = None


class CollaborationHub:
    def __init__(self, repository: Repository) -> None:
        self.repository = repository
        self._rooms: dict[int, RoomState] = defaultdict(RoomState)
        self._lock = asyncio.Lock()

    async def connect(self, document_id: int, websocket: WebSocket) -> RoomState:
        await websocket.accept()
        async with self._lock:
            room = self._rooms[document_id]
            room.peers.add(websocket)
            if room.latest_snapshot is None:
                try:
                    document = self.repository.get_document(document_id)
                    room.latest_snapshot = {
                        "type": "snapshot",
                        "markdown_content": document.markdown_content,
                        "content_json": document.content_json,
                        "update_blob": document.latest_update_blob,
                    }
                except KeyError:
                    room.latest_snapshot = None
            return room

    async def disconnect(self, document_id: int, websocket: WebSocket) -> None:
        async with self._lock:
            room = self._rooms.get(document_id)
            if room is None:
                return
            room.peers.discard(websocket)
            if not room.peers:
                self._rooms.pop(document_id, None)

    async def publish(self, document_id: int, sender: WebSocket, payload: dict) -> None:
        room = self._rooms[document_id]
        message_type = payload.get("type")
        if message_type == "snapshot":
            room.latest_snapshot = payload
            self.repository.save_snapshot(
                document_id=document_id,
                markdown_content=payload.get("markdown_content", ""),
                content_json=payload.get("content_json", {}),
                source="autosave",
                latest_update_blob=payload.get("update_blob", ""),
            )
        elif message_type == "sync":
            update_blob = payload.get("update_blob", "")
            if update_blob:
                self.repository.update_latest_blob(document_id, update_blob)
        disconnected: list[WebSocket] = []
        for peer in list(room.peers):
            if peer is sender:
                continue
            try:
                await peer.send_json(payload)
            except (WebSocketDisconnect, RuntimeError):
                disconnected.append(peer)

        if disconnected:
            async with self._lock:
                live_room = self._rooms.get(document_id)
                if live_room is None:
                    return
                for peer in disconnected:
                    live_room.peers.discard(peer)
                if not live_room.peers:
                    self._rooms.pop(document_id, None)
