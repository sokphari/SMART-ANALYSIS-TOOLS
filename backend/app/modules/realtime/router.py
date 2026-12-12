import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.redis import get_redis
from app.core.security import decode_access_token
from app.modules.users.models import RefreshSession, User

router = APIRouter()


class ClientEvent(BaseModel):
    event: str
    version: int = 1
    data: dict = Field(default_factory=dict)


class ConnectionManager:
    def __init__(self):
        self.connections: dict[str, set[WebSocket]] = {}

    async def connect(self, user_id: str, socket: WebSocket) -> bool:
        if len(self.connections.get(user_id, set())) >= 5:
            await socket.close(code=4429)
            return False
        await socket.accept()
        self.connections.setdefault(user_id, set()).add(socket)
        return True

    def disconnect(self, user_id: str, socket: WebSocket):
        group = self.connections.get(user_id, set())
        group.discard(socket)
        if not group:
            self.connections.pop(user_id, None)


manager = ConnectionManager()
logger = logging.getLogger("smarttrade")


def event_payload(event: str, data: dict) -> dict:
    return {"event": event, "version": 1, "timestamp": datetime.now(timezone.utc).isoformat(), "data": data}


@router.websocket("/ws/v1/realtime")
async def realtime(socket: WebSocket):
    settings = get_settings()
    origin = socket.headers.get("origin")
    if origin and origin not in settings.cors_origins and origin != settings.frontend_origin:
        await socket.close(code=4403)
        return
    token = socket.cookies.get(settings.access_cookie_name)
    try:
        claims = decode_access_token(token or "")
        user_id, session_id = uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
        async with get_session_factory()() as db:
            session = await db.get(RefreshSession, session_id)
            user = await db.get(User, user_id)
            if not session or session.user_id != user_id or session.revoked_at or not user or not user.is_active:
                raise ValueError("inactive")
    except Exception:
        await socket.close(code=4401)
        return
    if not await manager.connect(str(user_id), socket):
        return
    token_expiry = int(claims["exp"])
    pubsub = None
    channel = f"smarttrade:ws:user:{user_id}"
    try:
        pubsub = get_redis().pubsub()
        await pubsub.subscribe(channel)
        await socket.send_json(event_payload("system.status", {"status": "connected"}))
        logger.info("websocket.connected", extra={"user_id": str(user_id)})
        last_heartbeat = asyncio.get_running_loop().time()
        while True:
            if datetime.now(timezone.utc).timestamp() >= token_expiry:
                await socket.close(code=4401)
                break
            try:
                raw = await asyncio.wait_for(socket.receive_text(), timeout=1)
                if len(raw.encode("utf-8")) > 16_384:
                    await socket.close(code=1009)
                    break
                try:
                    event = ClientEvent.model_validate_json(raw)
                except ValidationError:
                    await asyncio.wait_for(socket.send_json(event_payload("system.error", {"code": "INVALID_EVENT"})), timeout=3)
                    continue
                if event.event == "system.ping":
                    await asyncio.wait_for(socket.send_json(event_payload("system.pong", {"status": "connected"})), timeout=3)
                else:
                    await asyncio.wait_for(socket.send_json(event_payload("system.error", {"code": "EVENT_UNSUPPORTED"})), timeout=3)
            except asyncio.TimeoutError:
                if asyncio.get_running_loop().time() - last_heartbeat >= 25:
                    await asyncio.wait_for(socket.send_json(event_payload("system.heartbeat", {"status": "connected"})), timeout=3)
                    last_heartbeat = asyncio.get_running_loop().time()
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0)
            if message and isinstance(message.get("data"), str):
                payload = json.loads(message["data"])
                if payload.get("event") == "system.session_revoked":
                    rotated = payload.get("data", {}).get("status") == "session_rotated"
                    await socket.close(code=4410 if rotated else 4403, reason="session_rotated" if rotated else "session_revoked")
                    break
                await asyncio.wait_for(socket.send_json(payload), timeout=3)
    except WebSocketDisconnect:
        pass
    except asyncio.TimeoutError:
        await socket.close(code=1013)
    except Exception:
        logger.warning("websocket.transport_error", extra={"user_id": str(user_id)})
        try:
            await socket.close(code=1013)
        except Exception:
            pass
    finally:
        manager.disconnect(str(user_id), socket)
        if pubsub is not None:
            try:
                await pubsub.unsubscribe(channel)
                await pubsub.aclose()
            except Exception:
                logger.warning("websocket.cleanup_error", extra={"user_id": str(user_id)})
        logger.info("websocket.disconnected", extra={"user_id": str(user_id)})


async def publish_user_event(user_id: str, event: str, data: dict) -> None:
    payload = event_payload(event, data)
    await get_redis().publish(f"smarttrade:ws:user:{user_id}", json.dumps(payload, default=str))
