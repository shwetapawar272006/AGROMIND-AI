import asyncio
from collections import defaultdict
from typing import Any, Dict, List, Optional, Set
from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.models.models import Notification


class ConnectionManager:
    """Manages WebSocket connections per user ID and room (e.g., auction_12)."""

    def __init__(self) -> None:
        self.user_sockets: Dict[int, Set[WebSocket]] = defaultdict(set)
        self.room_sockets: Dict[str, Set[WebSocket]] = defaultdict(set)
        self.event_loop: Optional[asyncio.AbstractEventLoop] = None

    async def connect_user(self, user_id: int, websocket: WebSocket) -> None:
        self.event_loop = asyncio.get_running_loop()
        await websocket.accept()
        self.user_sockets[user_id].add(websocket)

    def disconnect_user(self, user_id: int, websocket: WebSocket) -> None:
        self.user_sockets[user_id].discard(websocket)

    async def connect_room(self, room: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.room_sockets[room].add(websocket)

    def disconnect_room(self, room: str, websocket: WebSocket) -> None:
        self.room_sockets[room].discard(websocket)

    async def send_to_user(self, user_id: int, payload: Dict[str, Any]) -> None:
        dead: List[WebSocket] = []
        for ws in list(self.user_sockets.get(user_id, set())):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.user_sockets[user_id].discard(ws)

    async def broadcast_room(self, room: str, payload: Dict[str, Any]) -> None:
        dead: List[WebSocket] = []
        for ws in list(self.room_sockets.get(room, set())):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.room_sockets[room].discard(ws)


ws_manager = ConnectionManager()


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    category: str,
    channel: str = "in_app",
    meta: Optional[Dict[str, Any]] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        category=category,
        channel=channel,
        meta=meta or {},
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)

    # Best-effort async dispatch to live WebSocket clients
    payload = {
        "type": "notification", "id": notif.id, "title": notif.title,
        "message": notif.message, "category": notif.category, "meta": notif.meta or {},
        "created_at": notif.created_at.isoformat() if notif.created_at else None,
    }
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(ws_manager.send_to_user(user_id, payload))
    except RuntimeError:
        # FastAPI executes sync SQLAlchemy endpoints in worker threads.
        loop = ws_manager.event_loop
        if loop and loop.is_running():
            asyncio.run_coroutine_threadsafe(ws_manager.send_to_user(user_id, payload), loop)
    return notif
