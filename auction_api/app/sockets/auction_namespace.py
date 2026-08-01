"""Socket.IO real-time contract for the live auction room.

Namespace: /auction. Rooms are keyed per tournament ("tournament-{id}").
Server always recomputes bid amounts/validity — client-sent bid amounts (if
any) are advisory only.
"""
from __future__ import annotations

import jwt
import socketio

from app.auth.jwt_handler import decode_access_token
from app.models.entities import Role
from app.services.auction_state_manager import AuctionError, auction_state_manager

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")

# sid -> {"user_id": str, "role": Role, "team_id": str | None, "tournament_id": str | None}
_sessions: dict[str, dict] = {}


def _claims_for(sid: str) -> dict | None:
    return _sessions.get(sid)


def _presence_for(tournament_id: str) -> dict:
    in_room = [s for s in _sessions.values() if s.get("tournament_id") == tournament_id]
    connected_team_ids = sorted({s["team_id"] for s in in_room if s.get("team_id")})
    admin_connected = any(s.get("role") == Role.ADMIN for s in in_room)
    return {"connected_team_ids": connected_team_ids, "admin_connected": admin_connected}


@sio.on("connect", namespace="/auction")
async def connect(sid: str, environ: dict, auth: dict | None) -> bool:
    token = (auth or {}).get("token")
    if not token:
        return False
    try:
        claims = decode_access_token(token)
    except jwt.PyJWTError:
        return False
    _sessions[sid] = {"user_id": claims.sub, "role": claims.role, "team_id": claims.team_id, "tournament_id": None}
    return True


@sio.on("disconnect", namespace="/auction")
async def disconnect(sid: str) -> None:
    session = _sessions.pop(sid, None)
    tournament_id = session.get("tournament_id") if session else None
    if tournament_id:
        await sio.emit(
            "presence_updated", _presence_for(tournament_id), room=f"tournament-{tournament_id}", namespace="/auction"
        )


@sio.on("join_auction", namespace="/auction")
async def join_auction(sid: str, data: dict) -> None:
    tournament_id = data["tournament_id"]
    session = _sessions.get(sid)
    if session is not None:
        session["tournament_id"] = tournament_id
    await sio.enter_room(sid, f"tournament-{tournament_id}", namespace="/auction")
    state = await auction_state_manager.get_state(tournament_id)
    await sio.emit("auction_state_sync", state.model_dump(mode="json"), to=sid, namespace="/auction")
    await sio.emit(
        "presence_updated", _presence_for(tournament_id), room=f"tournament-{tournament_id}", namespace="/auction"
    )


def _require_admin(sid: str) -> bool:
    claims = _claims_for(sid)
    return claims is not None and claims["role"] == Role.ADMIN


@sio.on("present_player", namespace="/auction")
async def present_player(sid: str, data: dict) -> None:
    if not _require_admin(sid):
        await sio.emit("bid_rejected", {"reason": "Admin only"}, to=sid, namespace="/auction")
        return
    tournament_id = data["tournament_id"]
    try:
        await auction_state_manager.present_player(tournament_id)
    except AuctionError as exc:
        await sio.emit("bid_rejected", {"reason": str(exc)}, to=sid, namespace="/auction")


@sio.on("place_bid", namespace="/auction")
async def place_bid(sid: str, data: dict) -> None:
    claims = _claims_for(sid)
    if claims is None or claims["role"] != Role.TEAM_OWNER or not claims["team_id"]:
        await sio.emit("bid_rejected", {"reason": "Only team owners can bid"}, to=sid, namespace="/auction")
        return

    tournament_id = data["tournament_id"]
    custom_amount = data.get("amount")
    round_to = data.get("round_to")
    result = await auction_state_manager.place_bid(tournament_id, claims["team_id"], custom_amount, round_to)
    if not result.accepted:
        await sio.emit("bid_rejected", {"reason": result.reason}, to=sid, namespace="/auction")


@sio.on("reorder_queue", namespace="/auction")
async def reorder_queue(sid: str, data: dict) -> None:
    if not _require_admin(sid):
        await sio.emit("bid_rejected", {"reason": "Admin only"}, to=sid, namespace="/auction")
        return
    tournament_id = data["tournament_id"]
    try:
        await auction_state_manager.reorder_queue(tournament_id, data["player_ids"])
    except AuctionError as exc:
        await sio.emit("bid_rejected", {"reason": str(exc)}, to=sid, namespace="/auction")


@sio.on("pause_timer", namespace="/auction")
async def pause_timer(sid: str, data: dict) -> None:
    if not _require_admin(sid):
        return
    await auction_state_manager.pause_timer(data["tournament_id"])


@sio.on("resume_timer", namespace="/auction")
async def resume_timer(sid: str, data: dict) -> None:
    if not _require_admin(sid):
        return
    await auction_state_manager.resume_timer(data["tournament_id"])


@sio.on("force_resolve", namespace="/auction")
async def force_resolve(sid: str, data: dict) -> None:
    if not _require_admin(sid):
        return
    await auction_state_manager.force_resolve(data["tournament_id"])


@sio.on("end_auction", namespace="/auction")
async def end_auction(sid: str, data: dict) -> None:
    if not _require_admin(sid):
        await sio.emit("bid_rejected", {"reason": "Admin only"}, to=sid, namespace="/auction")
        return
    tournament_id = data["tournament_id"]
    try:
        await auction_state_manager.end_auction(tournament_id)
    except AuctionError as exc:
        await sio.emit("bid_rejected", {"reason": str(exc)}, to=sid, namespace="/auction")


@sio.on("start_next_round", namespace="/auction")
async def start_next_round(sid: str, data: dict) -> None:
    if not _require_admin(sid):
        await sio.emit("bid_rejected", {"reason": "Admin only"}, to=sid, namespace="/auction")
        return
    tournament_id = data["tournament_id"]
    try:
        await auction_state_manager.start_next_round(tournament_id)
    except AuctionError as exc:
        await sio.emit("bid_rejected", {"reason": str(exc)}, to=sid, namespace="/auction")


async def _broadcast(event: str, data: dict, room: str) -> None:
    await sio.emit(event, data, room=room, namespace="/auction")


auction_state_manager.set_broadcaster(_broadcast)
